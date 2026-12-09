package com.serviceforge.data;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.model.ReservationBatch;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Collections;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MockDataStoreConcurrencyTest {

    private MockDataStore dataStore;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
    }

    @Test
    void concurrentIdenticalRequestsCannotOversubscribeStockAndRemainIdempotent() throws Exception {
        int threadCount = 16;
        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger successes = new AtomicInteger();
        AtomicInteger repeats = new AtomicInteger();

        Future<?>[] futures = new Future<?>[threadCount];
        for (int i = 0; i < threadCount; i++) {
            futures[i] = pool.submit(() -> {
                ready.countDown();
                try {
                    start.await();
                    ReservationBatch batch = dataStore.reservePartsForJob(1L,
                            Collections.singletonList(line(3L, 1)));
                    if (batch.isRepeated()) {
                        repeats.incrementAndGet();
                    } else {
                        successes.incrementAndGet();
                    }
                    return batch;
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(interrupted);
                }
            });
        }

        ready.await();
        start.countDown();
        for (Future<?> future : futures) {
            future.get();
        }
        pool.shutdown();

        assertEquals(1, successes.get());
        assertEquals(threadCount - 1, repeats.get());
        assertEquals(0, dataStore.getPart(3L).orElseThrow().getQuantityAvailable());
        assertEquals(1, dataStore.getReservationsForJob(1L).size());

        try {
            dataStore.reservePartsForJob(1L, Collections.singletonList(line(3L, 1)));
        } catch (ReservationBadRequestException expected) {
            // Same key is idempotent, so it succeeds. A distinct quantity is the test below.
        }
        assertEquals(0, dataStore.getPart(3L).orElseThrow().getQuantityAvailable());

        try {
            dataStore.reservePartsForJob(1L, Collections.singletonList(line(3L, 2)));
            throw new AssertionError("Distinct quantity must not oversubscribe zero stock");
        } catch (ReservationBadRequestException expected) {
            assertEquals("Insufficient stock for part id 3", expected.getMessage());
        }
        assertEquals(0, dataStore.getPart(3L).orElseThrow().getQuantityAvailable());
    }

    private static ReservationLineRequest line(long partId, int quantity) {
        ReservationLineRequest line = new ReservationLineRequest();
        line.setPartId(partId);
        line.setQuantity(quantity);
        return line;
    }
}
