package com.serviceforge.data;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

import org.springframework.stereotype.Component;

import com.serviceforge.dto.PartLineRequest;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.Technician;

import jakarta.annotation.PostConstruct;

/**
 * In-memory mock data store. There is no real database in this repo (see AGENTS.md) —
 * everything here resets on restart, which is expected for a training boilerplate.
 */
@Component
public class MockDataStore {

    // Single lock guards jobs, parts and reservations so Feature 2 reservations are
    // serialised (ADR §2 Reason, AC15). Every mutating or stock-reading method must
    // run inside synchronized (lock).
    private final Object lock = new Object();

    private final List<Technician> technicians = new ArrayList<>();
    private final List<Job> jobs = new ArrayList<>();
    private final Map<Long, Part> parts = new HashMap<>();
    private final List<PartReservation> reservations = new ArrayList<>();
    private long jobIdSequence = 1;
    private long reservationIdSequence = 0;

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

        parts.put(1L, new Part(1L, "SKU-WIDGET-A", "Widget A", 5));
        parts.put(2L, new Part(2L, "SKU-GASKET-B", "Gasket B", 0));
        parts.put(3L, new Part(3L, "SKU-FILTER-C", "Filter C", 10));
    }

    public List<Technician> getAllTechnicians() {
        return Collections.unmodifiableList(technicians);
    }

    public Optional<Technician> findTechnician(Long id) {
        return technicians.stream().filter(t -> t.getId().equals(id)).findFirst();
    }

    public List<Job> getJobsForTechnician(Long technicianId) {
        synchronized (lock) {
            return jobs.stream()
                    .filter(j -> j.getTechnicianId().equals(technicianId))
                    .collect(Collectors.toList());
        }
    }

    public List<Job> getAllJobs() {
        synchronized (lock) {
            return new ArrayList<>(jobs);
        }
    }

    public Optional<Job> findJob(Long id) {
        synchronized (lock) {
            return jobs.stream().filter(j -> j.getId().equals(id)).findFirst();
        }
    }

    public Job save(Job job) {
        synchronized (lock) {
            jobs.add(job);
            return job;
        }
    }

    public Long nextJobId() {
        synchronized (lock) {
            return jobIdSequence++;
        }
    }

    public Optional<Part> findPart(Long id) {
        synchronized (lock) {
            return Optional.ofNullable(parts.get(id));
        }
    }

    /**
     * Atomically runs reservation checks 2-7 (ADR §2):
     *   2. job exists
     *   3. job is SCHEDULED
     *   4. each part exists
     *   5. no existing reservation for (jobId, partId)
     *   6. sufficient stock for every line
     *   7. decrement stock and append reservations
     * All checks run before any write, so a refused request leaves state unchanged (AC15).
     */
    public List<PartReservation> reserveParts(Long jobId, List<PartLineRequest> lines) {
        synchronized (lock) {
            // Check 2
            Job job = jobs.stream()
                    .filter(j -> j.getId().equals(jobId))
                    .findFirst()
                    .orElseThrow(() -> new IllegalArgumentException("No job with id " + jobId));

            // Check 3
            if (job.getStatus() != JobStatus.SCHEDULED) {
                throw new IllegalStateException(
                        "Job " + jobId + " is " + job.getStatus()
                                + "; parts can only be reserved for SCHEDULED jobs");
            }

            // Check 4
            for (PartLineRequest line : lines) {
                if (!parts.containsKey(line.getPartId())) {
                    throw new IllegalArgumentException("No part with id " + line.getPartId());
                }
            }

            // Check 5
            for (PartLineRequest line : lines) {
                boolean exists = reservations.stream()
                        .anyMatch(r -> r.getJobId().equals(jobId)
                                && r.getPartId().equals(line.getPartId()));
                if (exists) {
                    throw new IllegalStateException(
                            "Reservation already exists for job " + jobId
                                    + " and part " + line.getPartId());
                }
            }

            // Check 6
            for (PartLineRequest line : lines) {
                Part part = parts.get(line.getPartId());
                if (line.getQuantity() > part.getQuantityAvailable()) {
                    throw new IllegalStateException(
                            "Insufficient stock for part " + line.getPartId()
                                    + ": requested " + line.getQuantity()
                                    + ", available " + part.getQuantityAvailable());
                }
            }

            // Check 7
            List<PartReservation> created = new ArrayList<>();
            for (PartLineRequest line : lines) {
                Part current = parts.get(line.getPartId());
                Part decremented = new Part(
                        current.getId(),
                        current.getSku(),
                        current.getName(),
                        current.getQuantityAvailable() - line.getQuantity());
                parts.put(decremented.getId(), decremented);
                PartReservation reservation = new PartReservation(
                        ++reservationIdSequence,
                        jobId,
                        line.getPartId(),
                        line.getQuantity());
                reservations.add(reservation);
                created.add(reservation);
            }
            return created;
        }
    }
}
