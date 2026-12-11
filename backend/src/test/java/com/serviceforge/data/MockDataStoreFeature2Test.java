package com.serviceforge.data;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.serviceforge.dto.PartLineRequest;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;

class MockDataStoreFeature2Test {

    private MockDataStore store;
    private Long scheduledJobId;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
        // Seed guarantees jobs with ids 1, 2, 3 all SCHEDULED.
        scheduledJobId = 1L;
    }

    // --- Seed data ---

    @Test
    void seedsThreePartsWithExpectedQuantities() {
        Part p1 = store.findPart(1L).orElseThrow();
        Part p2 = store.findPart(2L).orElseThrow();
        Part p3 = store.findPart(3L).orElseThrow();

        assertAll(
                () -> assertEquals("SKU-WIDGET-A", p1.getSku()),
                () -> assertEquals("Widget A", p1.getName()),
                () -> assertEquals(5, p1.getQuantityAvailable()),
                () -> assertEquals(0, p2.getQuantityAvailable()),
                () -> assertEquals(10, p3.getQuantityAvailable()));
    }

    @Test
    void findPartReturnsEmptyForUnknownId() {
        assertTrue(store.findPart(999L).isEmpty());
    }

    // --- Check 2: job exists ---

    @Test
    void reserveThrowsIllegalArgumentWhenJobMissing() {
        IllegalArgumentException ex = assertThrows(
                IllegalArgumentException.class,
                () -> store.reserveParts(99L, List.of(line(1L, 1))));
        assertEquals("No job with id 99", ex.getMessage());
        assertEquals(5, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    // --- Check 3: job SCHEDULED ---

    @Test
    void reserveRejectsCompletedJob() {
        Job completed = new Job(store.nextJobId(), 1L, "Completed Co",
                LocalDateTime.now(), LocalDateTime.now().plusHours(1), JobStatus.COMPLETED);
        store.save(completed);

        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> store.reserveParts(completed.getId(), List.of(line(1L, 1))));
        assertTrue(ex.getMessage().contains("COMPLETED"));
        assertEquals(5, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    @Test
    void reserveRejectsCancelledJob() {
        Job cancelled = new Job(store.nextJobId(), 1L, "Cancelled Co",
                LocalDateTime.now(), LocalDateTime.now().plusHours(1), JobStatus.CANCELLED);
        store.save(cancelled);

        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> store.reserveParts(cancelled.getId(), List.of(line(1L, 1))));
        assertTrue(ex.getMessage().contains("CANCELLED"));
    }

    // --- Check 4: parts exist ---

    @Test
    void reserveRejectsUnknownPart() {
        IllegalArgumentException ex = assertThrows(
                IllegalArgumentException.class,
                () -> store.reserveParts(scheduledJobId, List.of(line(999L, 1))));
        assertEquals("No part with id 999", ex.getMessage());
    }

    // --- Check 5: no existing reservation ---

    @Test
    void reserveRejectsDuplicateJobAndPart() {
        store.reserveParts(scheduledJobId, List.of(line(1L, 1)));

        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> store.reserveParts(scheduledJobId, List.of(line(1L, 1))));
        assertTrue(ex.getMessage().contains("already exists"));
        assertEquals(4, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    // --- Check 6: sufficient stock ---

    @Test
    void reserveRejectsInsufficientStockAndLeavesAllLinesUnchanged() {
        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> store.reserveParts(scheduledJobId,
                        List.of(line(1L, 1), line(2L, 1))));
        assertTrue(ex.getMessage().contains("Insufficient stock for part 2"));
        assertEquals(5, store.findPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(0, store.findPart(2L).orElseThrow().getQuantityAvailable());
    }

    @Test
    void reserveRejectsQuantityExceedingStock() {
        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> store.reserveParts(scheduledJobId, List.of(line(1L, 6))));
        assertTrue(ex.getMessage().contains("Insufficient stock"));
        assertEquals(5, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    // --- Check 7: decrement and append ---

    @Test
    void reserveDecrementsStockAndAppendsReservationForSingleLine() {
        List<PartReservation> created = store.reserveParts(scheduledJobId, List.of(line(1L, 2)));

        assertEquals(1, created.size());
        PartReservation r = created.get(0);
        assertAll(
                () -> assertNotNull(r.getReservationId()),
                () -> assertEquals(scheduledJobId, r.getJobId()),
                () -> assertEquals(1L, r.getPartId()),
                () -> assertEquals(2, r.getQuantity()),
                () -> assertEquals(3, store.findPart(1L).orElseThrow().getQuantityAvailable()));
    }

    @Test
    void reserveDecrementsStockForMultiLine() {
        List<PartReservation> created = store.reserveParts(scheduledJobId,
                List.of(line(1L, 2), line(3L, 4)));

        assertAll(
                () -> assertEquals(2, created.size()),
                () -> assertEquals(3, store.findPart(1L).orElseThrow().getQuantityAvailable()),
                () -> assertEquals(6, store.findPart(3L).orElseThrow().getQuantityAvailable()));
    }

    @Test
    void reserveAllowsExactRemainingStock() {
        store.reserveParts(scheduledJobId, List.of(line(1L, 5)));
        assertEquals(0, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    // --- AC15: concurrency never below zero, repeated 10 rounds ---

    @Test
    void concurrentReservationsNeverOversellAndNeverGoNegative() throws Exception {
        int rounds = 10;
        for (int round = 0; round < rounds; round++) {
            MockDataStore roundStore = new MockDataStore();
            roundStore.seed();

            int threads = 10;
            CountDownLatch startGate = new CountDownLatch(1);
            CountDownLatch doneGate = new CountDownLatch(threads);
            AtomicInteger successes = new AtomicInteger();
            AtomicInteger failures = new AtomicInteger();
            ExecutorService pool = Executors.newFixedThreadPool(threads);

            for (int i = 0; i < threads; i++) {
                final Long raceJobId = roundStore.save(new Job(roundStore.nextJobId(), 1L,
                        "Race-" + i,
                        LocalDateTime.now(), LocalDateTime.now().plusHours(1),
                        JobStatus.SCHEDULED)).getId();
                pool.submit(() -> {
                    try {
                        startGate.await();
                        roundStore.reserveParts(raceJobId, List.of(line(1L, 1)));
                        successes.incrementAndGet();
                    } catch (IllegalStateException e) {
                        failures.incrementAndGet();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } finally {
                        doneGate.countDown();
                    }
                });
            }

            startGate.countDown();
            assertTrue(doneGate.await(5, TimeUnit.SECONDS), "round " + round + " timed out");
            pool.shutdownNow();

            int remaining = roundStore.findPart(1L).orElseThrow().getQuantityAvailable();
            assertAll("round " + round,
                    () -> assertEquals(5, successes.get(), "successes"),
                    () -> assertEquals(5, failures.get(), "failures"),
                    () -> assertEquals(0, remaining, "quantityAvailable"),
                    () -> assertTrue(remaining >= 0, "non-negative"));
        }
    }

    // --- DR2: nextJobId produces unique ids under contention ---

    @Test
    void nextJobIdProducesUniqueIdsUnderContention() throws Exception {
        int threads = 20;
        CountDownLatch startGate = new CountDownLatch(1);
        CountDownLatch doneGate = new CountDownLatch(threads);
        java.util.Set<Long> ids = java.util.Collections.synchronizedSet(new java.util.HashSet<>());
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        for (int i = 0; i < threads; i++) {
            pool.submit(() -> {
                try {
                    startGate.await();
                    ids.add(store.nextJobId());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    doneGate.countDown();
                }
            });
        }
        startGate.countDown();
        assertTrue(doneGate.await(5, TimeUnit.SECONDS));
        pool.shutdownNow();
        assertEquals(threads, ids.size());
    }

    // --- findJob ---

    @Test
    void findJobFindsScheduledJobs() {
        Optional<Job> job = store.findJob(scheduledJobId);
        assertTrue(job.isPresent());
        assertSame(JobStatus.SCHEDULED, job.get().getStatus());
    }

    private static PartLineRequest line(Long partId, int quantity) {
        PartLineRequest line = new PartLineRequest();
        line.setPartId(partId);
        line.setQuantity(quantity);
        return line;
    }
}
