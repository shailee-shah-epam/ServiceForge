package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartReservationLineRequest;
import com.serviceforge.dto.PartsReservationRequest;
import com.serviceforge.dto.PartsReservationResponse;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Part;
import com.serviceforge.model.PartReservation;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PartsReservationServiceTest {

    private MockDataStore dataStore;
    private PartsReservationService service;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
        service = new PartsReservationService(dataStore);
    }

    @AfterEach
    void seededStockInvariantHolds() {
        assertEquals(10, stockTotal(1L));
        assertEquals(5, stockTotal(2L));
        assertEquals(20, stockTotal(3L));
    }

    @Test
    void reservesAllLinesWhenStockAllows() {
        PartsReservationResponse response = service.reserve(1L, request(line(1L, 2), line(2L, 1)));

        assertEquals(8, part(1L).getQuantityAvailable());
        assertEquals(2, part(1L).getQuantityReserved());
        assertEquals(4, part(2L).getQuantityAvailable());
        assertEquals(1, part(2L).getQuantityReserved());
        assertEquals(2, response.getReservations().size());
        assertEquals(2, response.getReservations().get(0).getQuantityReservedForJob());
    }

    @Test
    void insufficientLineLeavesAllPartsUnchanged() {
        assertThrows(ConflictException.class, () -> service.reserve(1L, request(line(1L, 2), line(2L, 6))));

        assertEquals(10, part(1L).getQuantityAvailable());
        assertEquals(0, part(1L).getQuantityReserved());
        assertEquals(5, part(2L).getQuantityAvailable());
        assertEquals(0, part(2L).getQuantityReserved());
        assertFalse(dataStore.findReservation(1L, 1L).isPresent());
    }

    @Test
    void unknownJobThrowsNotFound() {
        assertThrows(ResourceNotFoundException.class, () -> service.reserve(999L, request(line(1L, 1))));

        assertEquals(10, part(1L).getQuantityAvailable());
    }

    @Test
    void completedAndCancelledJobsAreConflict() {
        for (JobStatus status : List.of(JobStatus.COMPLETED, JobStatus.CANCELLED)) {
            dataStore.findJob(1L).orElseThrow().setStatus(status);

            assertThrows(ConflictException.class, () -> service.reserve(1L, request(line(1L, 1))));
        }

        assertEquals(10, part(1L).getQuantityAvailable());
    }

    @Test
    void duplicatePartIdIsRejectedBeforeLookups() {
        assertThrows(InvalidRequestException.class,
                () -> service.reserve(999L, request(line(1L, 1), line(1L, 2))));
    }

    @Test
    void unknownPartThrowsNotFound() {
        assertThrows(ResourceNotFoundException.class, () -> service.reserve(1L, request(line(999L, 1))));

        assertEquals(10, part(1L).getQuantityAvailable());
    }

    @Test
    void tenConcurrentRequestsForFiveUnitsReserveExactlyFive() throws Exception {
        dataStore.addPart(new Part(4L, "Test Part", "SF-TST-004", 5));
        LocalDateTime base = LocalDateTime.of(2030, 1, 1, 8, 0);
        List<Long> jobIds = new ArrayList<>();
        for (int i = 0; i < 10; i++) {
            Long jobId = dataStore.nextJobId();
            dataStore.save(new Job(jobId, 3L, "Test Customer",
                    base.plusHours(i * 2L), base.plusHours(i * 2L + 1), JobStatus.SCHEDULED));
            jobIds.add(jobId);
        }

        ExecutorService pool = Executors.newFixedThreadPool(10);
        CountDownLatch ready = new CountDownLatch(10);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();
        try {
            for (Long jobId : jobIds) {
                Callable<Boolean> attempt = () -> {
                    ready.countDown();
                    start.await();
                    try {
                        service.reserve(jobId, request(line(4L, 1)));
                        return true;
                    } catch (ConflictException e) {
                        return false;
                    }
                };
                results.add(pool.submit(attempt));
            }
            ready.await();
            start.countDown();

            int successes = 0;
            int conflicts = 0;
            for (Future<Boolean> result : results) {
                if (result.get(10, TimeUnit.SECONDS)) {
                    successes++;
                } else {
                    conflicts++;
                }
            }

            assertEquals(5, successes);
            assertEquals(5, conflicts);
            assertEquals(0, part(4L).getQuantityAvailable());
            assertEquals(5, part(4L).getQuantityReserved());
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void repeatReservationIsAdditive() {
        service.reserve(1L, request(line(1L, 2)));
        PartsReservationResponse second = service.reserve(1L, request(line(1L, 3)));

        assertEquals(5, second.getReservations().get(0).getQuantityReservedForJob());
        assertEquals(5, part(1L).getQuantityAvailable());
        assertEquals(5, part(1L).getQuantityReserved());
        assertEquals(5, dataStore.findReservation(1L, 1L).orElseThrow().getQuantity());
    }

    @Test
    void jobFieldsUnchangedAfterReservation() {
        TechnicianAvailabilityService availability = new TechnicianAvailabilityService(dataStore);
        Job before = availability.getJobsForTechnician(1L).stream()
                .filter(j -> j.getId().equals(1L)).findFirst().orElseThrow();
        LocalDateTime startBefore = before.getStartTime();
        LocalDateTime endBefore = before.getEndTime();
        JobStatus statusBefore = before.getStatus();

        service.reserve(1L, request(line(1L, 1)));

        Job after = availability.getJobsForTechnician(1L).stream()
                .filter(j -> j.getId().equals(1L)).findFirst().orElseThrow();
        assertEquals(startBefore, after.getStartTime());
        assertEquals(endBefore, after.getEndTime());
        assertEquals(statusBefore, after.getStatus());
        assertEquals(1L, after.getTechnicianId());
    }

    @Test
    void lineAboveCapIsConflictBeforeStock() {
        ConflictException error = assertThrows(ConflictException.class,
                () -> service.reserve(1L, request(line(3L, 11))));

        assertTrue(error.getMessage().contains("limit is 10"));
        assertEquals(20, part(3L).getQuantityAvailable());
        assertEquals(0, part(3L).getQuantityReserved());
    }

    @Test
    void exactlyTenUnitsAgainstTenAvailableSucceeds() {
        dataStore.addPart(new Part(4L, "Test Part", "SF-TST-004", 10));

        service.reserve(1L, request(line(4L, 10)));

        assertEquals(0, part(4L).getQuantityAvailable());
        assertEquals(10, part(4L).getQuantityReserved());
    }

    @Test
    void lineAboveCapWithUnknownJobReturns404() {
        assertThrows(ResourceNotFoundException.class, () -> service.reserve(999L, request(line(3L, 11))));
    }

    @Test
    void lineAboveCapWithCompletedJobIsConflict() {
        dataStore.findJob(1L).orElseThrow().setStatus(JobStatus.COMPLETED);

        ConflictException error = assertThrows(ConflictException.class,
                () -> service.reserve(1L, request(line(3L, 11))));

        assertFalse(error.getMessage().isEmpty());
        assertEquals(20, part(3L).getQuantityAvailable());
    }

    @Test
    void lineAboveCapWithUnknownPartReturns404() {
        assertThrows(ResourceNotFoundException.class, () -> service.reserve(1L, request(line(999L, 11))));
    }

    @Test
    void applyFailureOnLaterLineRollsBackEarlierLines() {
        dataStore.addPart(new FailingPart(99L, "Failing Part", "SF-FAIL-099", 5));

        assertThrows(ReservationApplyException.class,
                () -> service.reserve(1L, request(line(1L, 2), line(99L, 1))));

        assertEquals(10, part(1L).getQuantityAvailable());
        assertEquals(0, part(1L).getQuantityReserved());
        assertEquals(5, part(99L).getQuantityAvailable());
        assertEquals(0, part(99L).getQuantityReserved());
        assertFalse(dataStore.findReservation(1L, 1L).isPresent());
        assertFalse(dataStore.findReservation(1L, 99L).isPresent());
    }

    @Test
    void createdTotalsEqualStoredTotals() {
        PartsReservationResponse response = service.reserve(1L, request(line(1L, 2)));

        assertEquals(2, response.getReservations().get(0).getQuantityAdded());
        assertEquals(2, response.getReservations().get(0).getQuantityReservedForJob());
        PartReservation stored = dataStore.findReservation(1L, 1L).orElseThrow();
        assertEquals(response.getReservations().get(0).getQuantityReservedForJob(), stored.getQuantity());
    }

    private Part part(Long partId) {
        return dataStore.findPart(partId).orElseThrow();
    }

    private int stockTotal(Long partId) {
        return part(partId).getQuantityAvailable() + part(partId).getQuantityReserved();
    }

    private static PartReservationLineRequest line(long partId, int quantity) {
        PartReservationLineRequest line = new PartReservationLineRequest();
        line.setPartId(partId);
        line.setQuantity(quantity);
        return line;
    }

    private static PartsReservationRequest request(PartReservationLineRequest... lines) {
        PartsReservationRequest request = new PartsReservationRequest();
        request.setParts(List.of(lines));
        return request;
    }

    /** Test double: the stock move fails, so the apply step must roll back earlier lines. */
    private static class FailingPart extends Part {

        FailingPart(Long id, String name, String sku, int quantityAvailable) {
            super(id, name, sku, quantityAvailable);
        }

        @Override
        public void moveAvailableToReserved(int quantity) {
            throw new IllegalStateException("injected apply failure");
        }
    }
}
