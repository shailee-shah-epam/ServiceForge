package com.serviceforge.data;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.InsufficientStockException;
import com.serviceforge.exception.InvalidReservationException;
import com.serviceforge.model.ReservationResult;

class MockDataStoreFeature2Test {

    private MockDataStore store;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
    }

    @Test
    void reservesPartsAndListsReservationsForTheJob() {
        ReservationResult result = store.reservePartsAtomically(1L,
                lines(new ReservationLineRequest(1L, 2L), new ReservationLineRequest(2L, 1L)));

        assertTrue(result.created());
        assertEquals(2, result.batch().getReservations().size());
        assertEquals(10, quantityOf(1L));
        assertEquals(7, quantityOf(2L));
        assertEquals(2, store.getReservationsForJob(1L).size());
    }

    @Test
    void rollsBackWhenAnyLineIsInsufficient() {
        int beforePart1 = quantityOf(1L);
        int beforePart2 = quantityOf(2L);
        int beforeReservations = store.getReservationsForJob(1L).size();

        try {
            store.reservePartsAtomically(1L,
                    lines(new ReservationLineRequest(1L, 1L), new ReservationLineRequest(2L, 99L)));
        } catch (InsufficientStockException ignored) {
            // Verified by unchanged stock and reservations below.
        }

        assertEquals(beforePart1, quantityOf(1L));
        assertEquals(beforePart2, quantityOf(2L));
        assertEquals(beforeReservations, store.getReservationsForJob(1L).size());
    }

    @Test
    void exactSuccessfulRetryReturnsSameBatchWithoutFurtherDecrement() {
        ReservationResult first = store.reservePartsAtomically(1L, lines(new ReservationLineRequest(1L, 12L)));
        ReservationResult retry = store.reservePartsAtomically(1L, lines(new ReservationLineRequest(1L, 12L)));

        assertTrue(first.created());
        assertFalse(retry.created());
        assertEquals(first.batch().getId(), retry.batch().getId());
        assertEquals(0, quantityOf(1L));
        assertEquals(1, store.getReservationsForJob(1L).size());
    }

    @Test
    void reorderedLinesUseTheSameCanonicalIdempotencyKey() {
        ReservationResult first = store.reservePartsAtomically(1L,
                lines(new ReservationLineRequest(1L, 2L), new ReservationLineRequest(2L, 1L)));
        ReservationResult retry = store.reservePartsAtomically(1L,
                lines(new ReservationLineRequest(2L, 1L), new ReservationLineRequest(1L, 2L)));

        assertTrue(first.created());
        assertFalse(retry.created());
        assertEquals(first.batch().getId(), retry.batch().getId());
        assertEquals(10, quantityOf(1L));
        assertEquals(7, quantityOf(2L));
        assertEquals(2, store.getReservationsForJob(1L).size());
    }

    @Test
    void changedQuantityCreatesANewBatch() {
        ReservationResult first = store.reservePartsAtomically(1L, lines(new ReservationLineRequest(1L, 2L)));
        ReservationResult second = store.reservePartsAtomically(1L, lines(new ReservationLineRequest(1L, 3L)));

        assertTrue(first.created());
        assertTrue(second.created());
        assertTrue(!first.batch().getId().equals(second.batch().getId()));
        assertEquals(7, quantityOf(1L));
    }

    @Test
    void rejectsDuplicatePartIds() {
        int before = quantityOf(1L);
        try {
            store.reservePartsAtomically(1L,
                    lines(new ReservationLineRequest(1L, 1L), new ReservationLineRequest(1L, 2L)));
        } catch (InvalidReservationException ignored) {
            // Verified by unchanged state below.
        }

        assertEquals(before, quantityOf(1L));
        assertEquals(0, store.getReservationsForJob(1L).size());
    }

    @Test
    void concurrentIdenticalRequestsCommitOnceAndReturnCreatedThenRetry() throws Exception {
        CountDownLatch start = new CountDownLatch(1);
        Callable<ReservationResult> task = () -> {
            start.await(5, TimeUnit.SECONDS);
            return store.reservePartsAtomically(1L, lines(new ReservationLineRequest(1L, 12L)));
        };

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<ReservationResult> f1 = executor.submit(task);
            Future<ReservationResult> f2 = executor.submit(task);
            start.countDown();

            ReservationResult r1 = f1.get(5, TimeUnit.SECONDS);
            ReservationResult r2 = f2.get(5, TimeUnit.SECONDS);
            assertNotNull(r1);
            assertNotNull(r2);

            int createdCount = (r1.created() ? 1 : 0) + (r2.created() ? 1 : 0);
            assertEquals(1, createdCount);
            assertEquals(r1.batch().getId(), r2.batch().getId());
            assertEquals(0, quantityOf(1L));
            assertEquals(1, store.getReservationsForJob(1L).size());
        } finally {
            executor.shutdownNow();
        }
    }

    @Test
    void concurrentDifferentRequestsDoNotOversubscribeStock() throws Exception {
        CountDownLatch start = new CountDownLatch(1);
        Callable<String> forJob1 = () -> {
            start.await(5, TimeUnit.SECONDS);
            try {
                store.reservePartsAtomically(1L, lines(new ReservationLineRequest(2L, 6L)));
                return "created";
            } catch (InsufficientStockException e) {
                return "insufficient";
            }
        };
        Callable<String> forJob2 = () -> {
            start.await(5, TimeUnit.SECONDS);
            try {
                store.reservePartsAtomically(2L, lines(new ReservationLineRequest(2L, 6L)));
                return "created";
            } catch (InsufficientStockException e) {
                return "insufficient";
            }
        };

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<String> f1 = executor.submit(forJob1);
            Future<String> f2 = executor.submit(forJob2);
            start.countDown();

            String s1 = f1.get(5, TimeUnit.SECONDS);
            String s2 = f2.get(5, TimeUnit.SECONDS);
            int successCount = ("created".equals(s1) ? 1 : 0) + ("created".equals(s2) ? 1 : 0);
            assertEquals(1, successCount);
            assertEquals(2, quantityOf(2L));
            assertEquals(1, store.getReservationsForJob(1L).size() + store.getReservationsForJob(2L).size());
        } finally {
            executor.shutdownNow();
        }
    }

    private int quantityOf(Long partId) {
        return store.findPart(partId).orElseThrow().getQuantityAvailable();
    }

    private static List<ReservationLineRequest> lines(ReservationLineRequest... values) {
        return List.of(values);
    }
}