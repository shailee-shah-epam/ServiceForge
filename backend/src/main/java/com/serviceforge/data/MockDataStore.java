package com.serviceforge.data;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.exception.ReservationNotFoundException;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationBatch;
import com.serviceforge.model.ReservationOperationOutcome;
import com.serviceforge.model.ReservationOperationResult;
import com.serviceforge.model.Technician;
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;

/**
 * In-memory mock data store. There is no real database in this repo (see AGENTS.md) —
 * everything here resets on restart, which is expected for a training boilerplate.
 */
@Component
public class MockDataStore {

    private final List<Technician> technicians = new ArrayList<>();
    private final List<Job> jobs = new ArrayList<>();
    private final List<Part> parts = new ArrayList<>();
    private final Map<Long, Map<String, ReservationBatch>> successfulBatches = new HashMap<>();
    private final Map<Long, List<PartReservation>> reservationsByJob = new HashMap<>();
    private final AtomicLong jobIdSequence = new AtomicLong(1);

    @PostConstruct
    public void seed() {
        technicians.add(new Technician(1L, "Jordan Reyes", "North"));
        technicians.add(new Technician(2L, "Priya Nair", "South"));
        technicians.add(new Technician(3L, "Sam Okafor", "East"));

        // Seed a couple of non-overlapping jobs so the calendar isn't empty on first run.
        jobs.add(new Job(nextJobId(), 1L, "Acme Corp",
                LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(11).withMinute(0).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));
        jobs.add(new Job(nextJobId(), 1L, "Northwind Traders",
                LocalDateTime.now().withHour(14).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(15).withMinute(30).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));
        jobs.add(new Job(nextJobId(), 2L, "Globex", LocalDateTime.now().withHour(10).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(12).withMinute(0).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));

        parts.add(new Part(1L, "Synthetic Filter", "SYN-FLT-001", 10));
        parts.add(new Part(2L, "Synthetic Belt", "SYN-BLT-002", 8));
        parts.add(new Part(3L, "Synthetic Valve", "SYN-VLV-003", 5));
    }

    public List<Technician> getAllTechnicians() {
        return Collections.unmodifiableList(technicians);
    }

    public Optional<Technician> findTechnician(Long id) {
        return technicians.stream().filter(t -> t.getId().equals(id)).findFirst();
    }

    public List<Job> getJobsForTechnician(Long technicianId) {
        return jobs.stream()
                .filter(j -> j.getTechnicianId().equals(technicianId))
                .collect(Collectors.toList());
    }

    public List<Job> getAllJobs() {
        return Collections.unmodifiableList(jobs);
    }

    public Job save(Job job) {
        jobs.add(job);
        return job;
    }

    public Long nextJobId() {
        return jobIdSequence.getAndIncrement();
    }

    public synchronized Optional<Part> findPart(Long id) {
        return parts.stream().filter(part -> part.getId().equals(id)).findFirst();
    }

    public synchronized Optional<Job> findJob(Long id) {
        return jobs.stream().filter(job -> job.getId().equals(id)).findFirst();
    }

    public synchronized ReservationOperationResult reservePartsAtomically(Long jobId, List<ReservationLineRequest> lines) {
        if (findJob(jobId).isEmpty()) {
            throw new ReservationNotFoundException("No job with id " + jobId);
        }
        if (lines == null || lines.isEmpty()) {
            throw new ReservationBadRequestException("Reservations must not be empty");
        }

        Map<Long, Integer> requestedByPart = new LinkedHashMap<>();
        for (ReservationLineRequest line : lines) {
            if (line == null || line.getPartId() == null) {
                throw new ReservationBadRequestException("Part id must be a positive integer");
            }
            if (line.getPartId() <= 0) {
                throw new ReservationBadRequestException("Part id must be a positive integer");
            }
            if (line.getQuantity() == null || line.getQuantity() <= 0) {
                throw new ReservationBadRequestException("Quantity must be a positive integer");
            }
            if (requestedByPart.containsKey(line.getPartId())) {
                throw new ReservationBadRequestException("Duplicate partId is not allowed");
            }
            requestedByPart.put(line.getPartId(), line.getQuantity());
        }

        List<Map.Entry<Long, Integer>> sortedLines = new ArrayList<>(requestedByPart.entrySet());
        sortedLines.sort((left, right) -> {
            int byPartId = Long.compare(left.getKey(), right.getKey());
            return byPartId != 0 ? byPartId : Integer.compare(left.getValue(), right.getValue());
        });
        String identity = sortedLines.stream()
                .map(entry -> entry.getKey() + ":" + entry.getValue())
                .collect(Collectors.joining("|"));

        ReservationBatch replay = successfulBatches
                .getOrDefault(jobId, Collections.emptyMap())
                .get(identity);
        if (replay != null) {
            return new ReservationOperationResult(replay, ReservationOperationOutcome.REPLAYED);
        }

        List<PartReservation> batchLines = new ArrayList<>();
        for (Map.Entry<Long, Integer> entry : sortedLines) {
            Optional<Part> partOptional = findPart(entry.getKey());
            if (partOptional.isEmpty()) {
                throw new ReservationNotFoundException("No part with id " + entry.getKey());
            }
            Part part = partOptional.get();
            if (part.getQuantityAvailable() < entry.getValue()) {
                throw new ReservationBadRequestException("Insufficient stock for part id " + entry.getKey());
            }
        }

        for (Map.Entry<Long, Integer> entry : sortedLines) {
            Part part = findPart(entry.getKey()).orElseThrow();
            part.setQuantityAvailable(part.getQuantityAvailable() - entry.getValue());
            batchLines.add(new PartReservation(jobId, part.getId(), part.getName(), part.getSku(), entry.getValue()));
        }

        ReservationBatch batch = new ReservationBatch(jobId, batchLines);
        successfulBatches.computeIfAbsent(jobId, ignored -> new HashMap<>()).put(identity, batch);
        reservationsByJob.computeIfAbsent(jobId, ignored -> new ArrayList<>()).addAll(batchLines);
        return new ReservationOperationResult(batch, ReservationOperationOutcome.CREATED);
    }

    public synchronized List<PartReservation> getReservationsForJob(Long jobId) {
        if (findJob(jobId).isEmpty()) {
            throw new ReservationNotFoundException("No job with id " + jobId);
        }

        Map<Long, PartReservation> aggregated = new LinkedHashMap<>();
        for (PartReservation reservation : reservationsByJob.getOrDefault(jobId, Collections.emptyList())) {
            PartReservation existing = aggregated.get(reservation.getPartId());
            if (existing == null) {
                aggregated.put(reservation.getPartId(), reservation);
            } else {
                aggregated.put(reservation.getPartId(), new PartReservation(
                        jobId,
                        reservation.getPartId(),
                        reservation.getName(),
                        reservation.getSku(),
                        existing.getQuantityReserved() + reservation.getQuantityReserved()));
            }
        }
        return Collections.unmodifiableList(new ArrayList<>(aggregated.values()));
    }
}
