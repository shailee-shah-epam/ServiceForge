package com.serviceforge.service;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.stereotype.Service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartReservationLineRequest;
import com.serviceforge.dto.PartReservationLineResponse;
import com.serviceforge.dto.PartsReservationRequest;
import com.serviceforge.dto.PartsReservationResponse;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;

@Service
public class PartsReservationService {

    static final int MAX_UNITS_PER_LINE = 10;

    private final MockDataStore dataStore;

    public PartsReservationService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public PartsReservationResponse reserve(Long jobId, PartsReservationRequest request) {
        List<PartReservationLineRequest> lines = request.getParts();
        rejectDuplicateParts(lines);
        return dataStore.inStockLock(() -> reserveUnderLock(jobId, lines));
    }

    private void rejectDuplicateParts(List<PartReservationLineRequest> lines) {
        Set<Long> seen = new HashSet<>();
        for (PartReservationLineRequest line : lines) {
            if (!seen.add(line.getPartId())) {
                throw new InvalidRequestException("part " + line.getPartId() + " is listed more than once");
            }
        }
    }

    private PartsReservationResponse reserveUnderLock(Long jobId, List<PartReservationLineRequest> lines) {
        Job job = dataStore.findJob(jobId)
                .orElseThrow(() -> new ResourceNotFoundException("No job with id " + jobId));
        if (job.getStatus() != JobStatus.SCHEDULED) {
            throw new ConflictException("Job " + jobId + " is " + job.getStatus() + "; only SCHEDULED jobs can reserve parts");
        }

        List<Part> parts = new ArrayList<>();
        for (PartReservationLineRequest line : lines) {
            parts.add(dataStore.findPart(line.getPartId())
                    .orElseThrow(() -> new ResourceNotFoundException("No part with id " + line.getPartId())));
        }

        for (PartReservationLineRequest line : lines) {
            if (line.getQuantity() > MAX_UNITS_PER_LINE) {
                throw new ConflictException("Line for part " + line.getPartId() + " requests " + line.getQuantity()
                        + " units; the limit is " + MAX_UNITS_PER_LINE + " per line");
            }
        }

        for (int i = 0; i < lines.size(); i++) {
            int requested = lines.get(i).getQuantity();
            int available = parts.get(i).getQuantityAvailable();
            if (requested > available) {
                throw new ConflictException("Insufficient stock for part " + parts.get(i).getId()
                        + ": requested " + requested + ", available " + available);
            }
        }

        List<PlannedLine> plan = new ArrayList<>();
        for (int i = 0; i < lines.size(); i++) {
            Part part = parts.get(i);
            int quantity = lines.get(i).getQuantity();
            int existing = dataStore.findReservation(jobId, part.getId())
                    .map(PartReservation::getQuantity)
                    .orElse(0);
            plan.add(new PlannedLine(part, quantity, Math.addExact(existing, quantity)));
        }

        moveStock(plan);
        recordReservations(jobId, plan);

        List<PartReservationLineResponse> responses = new ArrayList<>();
        for (PlannedLine line : plan) {
            responses.add(new PartReservationLineResponse(line.part().getId(), line.quantity(), line.quantityReservedForJob()));
        }
        return new PartsReservationResponse(jobId, responses);
    }

    private void moveStock(List<PlannedLine> plan) {
        List<PlannedLine> moved = new ArrayList<>();
        try {
            for (PlannedLine line : plan) {
                line.part().moveAvailableToReserved(line.quantity());
                moved.add(line);
            }
        } catch (RuntimeException e) {
            for (int i = moved.size() - 1; i >= 0; i--) {
                moved.get(i).part().undoMoveAvailableToReserved(moved.get(i).quantity());
            }
            throw new ReservationApplyException("parts reservation could not be applied; no stock was changed");
        }
    }

    private void recordReservations(Long jobId, List<PlannedLine> plan) {
        for (PlannedLine line : plan) {
            Long partId = line.part().getId();
            dataStore.findReservation(jobId, partId).ifPresentOrElse(
                    reservation -> reservation.addQuantity(line.quantity()),
                    () -> dataStore.addReservation(new PartReservation(jobId, partId, line.quantity())));
        }
    }

    private record PlannedLine(Part part, int quantity, int quantityReservedForJob) {
    }
}
