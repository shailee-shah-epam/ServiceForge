package com.serviceforge.data;

import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.exception.ReservationNotFoundException;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.ReservationOperationOutcome;
import com.serviceforge.model.ReservationOperationResult;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MockDataStoreFeature2Test {

    private MockDataStore store;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
    }

    @Test
    void lookupAndInsufficientStockAreAtomic() {
        assertEquals("Synthetic Filter", store.findPart(1L).orElseThrow().getName());

        List<ReservationLineRequest> lines = new ArrayList<>();
        lines.add(line(1L, 5));
        lines.add(line(2L, 9));

        assertThrows(ReservationBadRequestException.class,
                () -> store.reservePartsAtomically(1L, lines));
        assertEquals(10, store.findPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(8, store.findPart(2L).orElseThrow().getQuantityAvailable());
        assertEquals(0, store.getReservationsForJob(1L).size());
    }

    @Test
    void exactStockAndReplayHaveNoDuplicateWrites() {
        ReservationOperationResult created = store.reservePartsAtomically(1L, List.of(line(1L, 10)));

        assertEquals(ReservationOperationOutcome.CREATED, created.getOutcome());
        assertEquals(0, store.findPart(1L).orElseThrow().getQuantityAvailable());

        ReservationOperationResult replay = store.reservePartsAtomically(1L, List.of(line(1L, 10)));

        assertEquals(ReservationOperationOutcome.REPLAYED, replay.getOutcome());
        assertEquals(0, store.findPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(1, store.getReservationsForJob(1L).size());
        assertEquals(10, store.getReservationsForJob(1L).get(0).getQuantityReserved());
    }

    @Test
    void duplicateUnknownJobAndUnknownPartRejectWithoutWrites() {
        assertThrows(ReservationBadRequestException.class,
                () -> store.reservePartsAtomically(1L, List.of(line(1L, 1), line(1L, 2))));
        assertThrows(ReservationBadRequestException.class,
                () -> store.reservePartsAtomically(1L, List.of()));
        assertThrows(ReservationBadRequestException.class,
                () -> store.reservePartsAtomically(1L, List.of(line(1L, 0))));
        assertThrows(ReservationNotFoundException.class,
                () -> store.reservePartsAtomically(999L, List.of(line(1L, 1))));
        assertThrows(ReservationNotFoundException.class,
                () -> store.reservePartsAtomically(1L, List.of(line(999L, 1))));
        assertEquals(10, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    @Test
    void concurrentReservationRequestsCannotOversubscribeStock() throws Exception {
        for (long jobId = 100; jobId < 120; jobId++) {
            store.save(new Job(jobId, 1L, "Synthetic Customer", LocalDateTime.now(),
                    LocalDateTime.now().plusHours(1), JobStatus.SCHEDULED));
        }

        ExecutorService executor = Executors.newFixedThreadPool(20);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();
        for (long jobId = 100; jobId < 120; jobId++) {
            long currentJobId = jobId;
            results.add(executor.submit(() -> {
                start.await();
                try {
                    store.reservePartsAtomically(currentJobId, List.of(line(1L, 1)));
                    return true;
                } catch (ReservationBadRequestException exception) {
                    return false;
                }
            }));
        }

        start.countDown();
        int successCount = 0;
        for (Future<Boolean> result : results) {
            if (result.get(5, TimeUnit.SECONDS)) {
                successCount++;
            }
        }
        executor.shutdownNow();

        assertEquals(10, successCount);
        assertEquals(0, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    private ReservationLineRequest line(Long partId, Integer quantity) {
        ReservationLineRequest line = new ReservationLineRequest();
        line.setPartId(partId);
        line.setQuantity(quantity);
        return line;
    }
}
