package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.dto.ReservationLineResponse;
import com.serviceforge.dto.ReservationBatchResponse;
import com.serviceforge.dto.ReservePartsRequest;
import com.serviceforge.exception.ReservationNotFoundException;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationBatch;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.stream.Collectors;

@Service
public class PartReservationService {

    private final MockDataStore dataStore;

    public PartReservationService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public ReservationBatch reservePartsForJob(Long jobId, ReservePartsRequest request) {
        List<ReservationLineRequest> lines = request == null ? null : request.getReservations();
        return dataStore.reservePartsForJob(jobId, lines);
    }

    public ReservationBatch reservePartsForJob(Long jobId, List<ReservationLineRequest> lines) {
        return dataStore.reservePartsForJob(jobId, lines);
    }

    public ReservationBatchResponse toBatchResponse(ReservationBatch batch) {
        return new ReservationBatchResponse(batch.getJobId(), batch.getReservations().stream()
                .map(this::toLineResponse)
                .collect(Collectors.toList()));
    }

    public List<ReservationLineResponse> getReservationsForJob(Long jobId) {
        if (dataStore.findJob(jobId).isEmpty()) {
            throw new ReservationNotFoundException("No job with id " + jobId);
        }
        return dataStore.getReservationsForJob(jobId).stream()
                .map(this::toLineResponse)
                .collect(Collectors.toList());
    }

    private ReservationLineResponse toLineResponse(PartReservation reservation) {
        return new ReservationLineResponse(
                reservation.getPartId(),
                reservation.getName(),
                reservation.getSku(),
                reservation.getQuantityReserved());
    }
}
