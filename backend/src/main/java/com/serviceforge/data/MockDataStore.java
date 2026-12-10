package com.serviceforge.data;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;

import org.springframework.stereotype.Component;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.InsufficientStockException;
import com.serviceforge.exception.InvalidReservationException;
import com.serviceforge.exception.UnknownJobException;
import com.serviceforge.exception.UnknownPartException;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationBatch;
import com.serviceforge.model.ReservationResult;
import com.serviceforge.model.Technician;

import jakarta.annotation.PostConstruct;

/**
 * In-memory mock data store. There is no real database in this repo (see AGENTS.md) —
 * everything here resets on restart, which is expected for a training boilerplate.
 *
 * Every method touching jobs, parts or reservation batches shares this object's monitor, so a
 * reservation commits stock and batch together and readers never see a partial state. The lock
 * is process-local; multi-JVM or shared persistence needs a new concurrency decision.
 */
@Component
public class MockDataStore {

    private static final String MSG_LINES_REQUIRED = "Reservations must contain at least one line";

    private final List<Technician> technicians = new ArrayList<>();
    private final List<Job> jobs = new ArrayList<>();
    private final AtomicLong jobIdSequence = new AtomicLong(1);

    private final List<Part> parts = new ArrayList<>();
    private final List<ReservationBatch> reservationBatches = new ArrayList<>();
    private final Map<String, ReservationBatch> batchesByKey = new HashMap<>();
    private long reservationBatchSequence = 1;

    private record Line(long partId, int quantity) {
    }

    @PostConstruct
    public synchronized void seed() {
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

        parts.add(new Part(1L, "Synthetic Brake Pad", "SBP-001", 12));
        parts.add(new Part(2L, "Synthetic Oil Filter", "SOF-002", 8));
        parts.add(new Part(3L, "Synthetic Spark Plug", "SSP-003", 20));
    }

    public List<Technician> getAllTechnicians() {
        return Collections.unmodifiableList(technicians);
    }

    public Optional<Technician> findTechnician(Long id) {
        return technicians.stream().filter(t -> t.getId().equals(id)).findFirst();
    }

    public synchronized List<Job> getJobsForTechnician(Long technicianId) {
        return jobs.stream()
                .filter(j -> j.getTechnicianId().equals(technicianId))
                .collect(Collectors.toList());
    }

    public synchronized List<Job> getAllJobs() {
        return List.copyOf(jobs);
    }

    public synchronized Optional<Job> findJob(Long id) {
        return findJobUnlocked(id);
    }

    public synchronized Job save(Job job) {
        jobs.add(job);
        return job;
    }

    public Long nextJobId() {
        return jobIdSequence.getAndIncrement();
    }

    public synchronized Optional<Part> findPart(Long id) {
        return findPartUnlocked(id);
    }

    public synchronized List<Part> getAllParts() {
        return List.copyOf(parts);
    }

    public synchronized List<PartReservation> getReservationsForJob(Long jobId) {
        if (findJobUnlocked(jobId).isEmpty()) {
            throw new UnknownJobException(jobId);
        }
        return reservationBatches.stream()
                .filter(b -> b.getJobId().equals(jobId))
                .flatMap(b -> b.getReservations().stream())
                .collect(Collectors.toUnmodifiableList());
    }

    /**
     * Validates, de-duplicates by canonical key, checks stock and commits stock plus batch as one
     * critical section. Any failure leaves parts and batches untouched.
     */
    public synchronized ReservationResult reservePartsAtomically(Long jobId, List<ReservationLineRequest> requested) {
        // 1. Structural validation, on a private copy of the caller's values.
        if (jobId == null || jobId <= 0) {
            throw new InvalidReservationException("jobId must be a positive integer");
        }
        if (requested == null || requested.isEmpty()) {
            throw new InvalidReservationException(MSG_LINES_REQUIRED);
        }
        List<Line> lines = new ArrayList<>();
        Set<Long> seenPartIds = new HashSet<>();
        for (ReservationLineRequest line : new ArrayList<>(requested)) {
            if (line == null) {
                throw new InvalidReservationException("Reservation line must not be null");
            }
            Long partId = line.getPartId();
            Long quantity = line.getQuantity();
            if (partId == null) {
                throw new InvalidReservationException("Reservation partId is required");
            }
            if (quantity == null) {
                throw new InvalidReservationException("Reservation quantity is required");
            }
            if (quantity <= 0) {
                throw new InvalidReservationException(
                        "Reservation quantity must be greater than zero for part id " + partId);
            }
            if (quantity > Integer.MAX_VALUE) {
                throw new InvalidReservationException(
                        "Reservation quantity must be an integer between 1 and 2147483647");
            }
            if (!seenPartIds.add(partId)) {
                throw new InvalidReservationException("Duplicate part id " + partId + " in reservation request");
            }
            lines.add(new Line(partId, quantity.intValue()));
        }

        // 2. The job must exist.
        if (findJobUnlocked(jobId).isEmpty()) {
            throw new UnknownJobException(jobId);
        }

        // 3. Every part must exist.
        Map<Long, Part> partsById = new HashMap<>();
        for (Line line : lines) {
            Part part = findPartUnlocked(line.partId())
                    .orElseThrow(() -> new UnknownPartException(line.partId()));
            partsById.put(line.partId(), part);
        }

        // 4-5. An exact successful retry returns the original batch before any availability check.
        List<Line> sorted = new ArrayList<>(lines);
        sorted.sort(Comparator.comparingLong(Line::partId));
        String key = canonicalKey(jobId, sorted);
        ReservationBatch existing = batchesByKey.get(key);
        if (existing != null) {
            return new ReservationResult(existing, false);
        }

        // 6. Availability for a new allocation; first insufficient part in part-id order rejects everything.
        for (Line line : sorted) {
            int available = partsById.get(line.partId()).getQuantityAvailable();
            if (line.quantity() > available) {
                throw new InsufficientStockException(line.partId(), line.quantity(), available);
            }
        }

        // 7. Commit every decrement and the batch together.
        List<PartReservation> batchLines = new ArrayList<>();
        for (Line line : lines) {
            Part part = partsById.get(line.partId());
            replacePart(part.withQuantityAvailable(part.getQuantityAvailable() - line.quantity()));
            batchLines.add(new PartReservation(part.getId(), part.getName(), part.getSku(), line.quantity()));
        }
        ReservationBatch batch = new ReservationBatch(reservationBatchSequence++, jobId, batchLines);
        reservationBatches.add(batch);
        batchesByKey.put(key, batch);
        return new ReservationResult(batch, true);
    }

    private Optional<Job> findJobUnlocked(Long id) {
        return jobs.stream().filter(j -> j.getId().equals(id)).findFirst().map(MockDataStore::copyOf);
    }

    private Optional<Part> findPartUnlocked(Long id) {
        return parts.stream().filter(p -> p.getId().equals(id)).findFirst();
    }

    private void replacePart(Part updated) {
        for (int i = 0; i < parts.size(); i++) {
            if (parts.get(i).getId().equals(updated.getId())) {
                parts.set(i, updated);
                return;
            }
        }
    }

    private static String canonicalKey(Long jobId, List<Line> sortedLines) {
        StringBuilder key = new StringBuilder().append(jobId);
        for (Line line : sortedLines) {
            key.append('|').append(line.partId()).append(':').append(line.quantity());
        }
        return key.toString();
    }

    private static Job copyOf(Job job) {
        return new Job(job.getId(), job.getTechnicianId(), job.getCustomerName(),
                job.getStartTime(), job.getEndTime(), job.getStatus());
    }
}
