package com.serviceforge.data;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.exception.ReservationNotFoundException;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationBatch;
import com.serviceforge.model.Technician;
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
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
    private final AtomicLong jobIdSequence = new AtomicLong(1);
    private final Map<Long, Part> parts = new HashMap<>();
    private final Map<Long, List<PartReservation>> reservationsByJob = new HashMap<>();
    private final Map<String, ReservationBatch> successfulReservationsByIdempotencyKey = new HashMap<>();
    private boolean seeded;

    @PostConstruct
    public void seed() {
        if (seeded) {
            return;
        }
        seeded = true;

        technicians.add(new Technician(1L, "Jordan Reyes", "North"));
        technicians.add(new Technician(2L, "Priya Nair", "South"));
        technicians.add(new Technician(3L, "Sam Okafor", "East"));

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

        parts.put(1L, new Part(1L, "Synthetic Filter", "SYN-FLTR-001", 10));
        parts.put(2L, new Part(2L, "Synthetic Belt", "SYN-BLT-002", 5));
        parts.put(3L, new Part(3L, "Synthetic Valve", "SYN-VLV-003", 1));
    }

    public synchronized List<Technician> getAllTechnicians() {
        return Collections.unmodifiableList(technicians);
    }

    public synchronized Optional<Technician> findTechnician(Long id) {
        return technicians.stream().filter(t -> t.getId().equals(id)).findFirst();
    }

    public synchronized List<Job> getJobsForTechnician(Long technicianId) {
        return jobs.stream()
                .filter(j -> j.getTechnicianId().equals(technicianId))
                .collect(Collectors.toList());
    }

    public synchronized List<Job> getAllJobs() {
        return Collections.unmodifiableList(jobs);
    }

    public synchronized Optional<Job> findJob(Long id) {
        return jobs.stream().filter(job -> job.getId().equals(id)).findFirst();
    }

    public synchronized Job save(Job job) {
        jobs.add(job);
        return job;
    }

    public Long nextJobId() {
        return jobIdSequence.getAndIncrement();
    }

    public synchronized Optional<Part> findPart(Long id) {
        Part part = parts.get(id);
        return Optional.ofNullable(part);
    }

    public synchronized Optional<Part> getPart(Long id) {
        return findPart(id);
    }

    public synchronized Part getPartById(Long id) {
        return parts.get(id);
    }

    public synchronized List<PartReservation> getReservationsForJob(Long jobId) {
        if (!findJob(jobId).isPresent()) {
            throw new ReservationNotFoundException("No job with id " + jobId);
        }
        return Collections.unmodifiableList(reservationsByJob
                .getOrDefault(jobId, Collections.emptyList()));
    }

    public synchronized ReservationBatch reservePartsForJob(Long jobId, List<ReservationLineRequest> lines) {
        if (!findJob(jobId).isPresent()) {
            throw new ReservationNotFoundException("No job with id " + jobId);
        }
        if (lines == null || lines.isEmpty()) {
            throw new ReservationBadRequestException("Reservations must not be empty");
        }

        Set<Long> seenPartIds = new HashSet<>();
        List<ReservationLineRequest> canonicalLines = new ArrayList<>();
        for (ReservationLineRequest line : lines) {
            if (line == null || line.getPartId() == null) {
                throw new ReservationBadRequestException("Part id must be present");
            }
            if (line.getQuantity() == null || line.getQuantity() <= 0) {
                throw new ReservationBadRequestException("Quantity must be a positive integer");
            }
            if (!seenPartIds.add(line.getPartId())) {
                throw new ReservationBadRequestException("Duplicate part id " + line.getPartId());
            }
            canonicalLines.add(line);
        }

        canonicalLines.sort((left, right) -> left.getPartId().compareTo(right.getPartId()));

        Map<Long, Part> localParts = new HashMap<>();
        for (ReservationLineRequest line : canonicalLines) {
            Part part = parts.get(line.getPartId());
            if (part == null) {
                throw new ReservationNotFoundException("No part with id " + line.getPartId());
            }
            localParts.put(line.getPartId(), part);
        }

        String key = canonicalKey(jobId, canonicalLines);
        ReservationBatch successfulBatch = successfulReservationsByIdempotencyKey.get(key);
        if (successfulBatch != null) {
            return new ReservationBatch(successfulBatch.getJobId(), successfulBatch.getReservations(), true);
        }

        for (ReservationLineRequest line : canonicalLines) {
            Part part = localParts.get(line.getPartId());
            if (line.getQuantity() > part.getQuantityAvailable()) {
                throw new ReservationBadRequestException("Insufficient stock for part id " + line.getPartId());
            }
        }

        List<PartReservation> batchLines = new ArrayList<>();
        Map<Long, Integer> stagedQuantities = new HashMap<>();
        for (ReservationLineRequest line : canonicalLines) {
            Part part = localParts.get(line.getPartId());
            int remaining = part.getQuantityAvailable() - line.getQuantity();
            stagedQuantities.put(line.getPartId(), remaining);
            batchLines.add(new PartReservation(jobId, line.getPartId(), part.getName(), part.getSku(), line.getQuantity()));
        }

        stagedQuantities.forEach((partId, quantity) -> parts.get(partId).setQuantityAvailable(quantity));
        reservationsByJob.computeIfAbsent(jobId, ignored -> new ArrayList<>()).addAll(batchLines);

        ReservationBatch batch = new ReservationBatch(jobId, batchLines);
        successfulReservationsByIdempotencyKey.put(key, batch);
        return batch;
    }

    private String canonicalKey(Long jobId, List<ReservationLineRequest> lines) {
        StringBuilder key = new StringBuilder(jobId.toString()).append('|');
        for (int i = 0; i < lines.size(); i++) {
            ReservationLineRequest line = lines.get(i);
            key.append(line.getPartId()).append(':').append(line.getQuantity());
            if (i + 1 < lines.size()) {
                key.append(';');
            }
        }
        return key.toString();
    }
}
