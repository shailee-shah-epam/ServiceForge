package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ReservationLineRequest;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.exception.ReservationNotFoundException;
import com.serviceforge.model.ReservationBatch;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PartReservationServiceTest {

    private MockDataStore dataStore;
    private PartReservationService service;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
        service = new PartReservationService(dataStore);
    }

    @Test
    void reservesValidBatchAndMakesStockAndReservationsVisible() {
        ReservationBatch batch = service.reservePartsForJob(1L, lines(line(1L, 2)));

        assertFalse(batch.isRepeated());
        assertEquals(8, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(1, service.getReservationsForJob(1L).size());
        assertEquals(1L, service.getReservationsForJob(1L).get(0).getId());
        assertEquals(2, service.getReservationsForJob(1L).get(0).getQuantityReserved());
    }

    @Test
    void mixedInsufficientBatchIsAtomic() {
        int stock1 = dataStore.getPart(1L).orElseThrow().getQuantityAvailable();
        int stock2 = dataStore.getPart(2L).orElseThrow().getQuantityAvailable();

        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(1L, 1), line(2L, 6))));

        assertEquals(stock1, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(stock2, dataStore.getPart(2L).orElseThrow().getQuantityAvailable());
        assertTrue(dataStore.getReservationsForJob(1L).isEmpty());
    }

    @Test
    void unknownJobAndUnknownPartPerformNoWrites() {
        int stock = dataStore.getPart(1L).orElseThrow().getQuantityAvailable();

        assertThrows(ReservationNotFoundException.class,
                () -> service.reservePartsForJob(999L, lines(line(1L, 1))));
        assertThrows(ReservationNotFoundException.class,
                () -> service.reservePartsForJob(1L, lines(line(999L, 1))));

        assertEquals(stock, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertTrue(dataStore.getReservationsForJob(1L).isEmpty());
    }

    @Test
    void rejectsInvalidEmptyDuplicateAndMissingLineDataWithoutWrites() {
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, Collections.emptyList()));
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(1L, 0))));
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(1L, -1))));

        ReservationLineRequest missingPart = new ReservationLineRequest();
        missingPart.setQuantity(1);
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(missingPart)));

        ReservationLineRequest missingQuantity = new ReservationLineRequest();
        missingQuantity.setPartId(1L);
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(missingQuantity)));

        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(1L, 1), line(1L, 2))));

        assertEquals(10, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertTrue(dataStore.getReservationsForJob(1L).isEmpty());
    }

    @Test
    void identicalRepeatedRequestIsCanonicalAndNotAppliedTwice() {
        ReservationBatch first = service.reservePartsForJob(1L,
                lines(line(2L, 2), line(1L, 2)));
        ReservationBatch repeated = service.reservePartsForJob(1L,
                lines(line(1L, 2), line(2L, 2)));

        assertFalse(first.isRepeated());
        assertTrue(repeated.isRepeated());
        assertEquals(8, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(3, dataStore.getPart(2L).orElseThrow().getQuantityAvailable());
        assertEquals(2, service.getReservationsForJob(1L).size());
    }

    @Test
    void exactStockBoundaryLeavesStockAtZero() {
        ReservationBatch batch = service.reservePartsForJob(1L, lines(line(3L, 1)));

        assertFalse(batch.isRepeated());
        assertEquals(0, dataStore.getPart(3L).orElseThrow().getQuantityAvailable());
        ReservationBatch repeated = service.reservePartsForJob(1L, lines(line(3L, 1)));
        assertTrue(repeated.isRepeated());
        assertEquals(0, dataStore.getPart(3L).orElseThrow().getQuantityAvailable());
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(3L, 2))));
    }

    @Test
    void failedThenCorrectedRequestIsNotAccidentallyIdempotent() {
        assertThrows(ReservationBadRequestException.class,
                () -> service.reservePartsForJob(1L, lines(line(2L, 6))));

        ReservationBatch corrected = service.reservePartsForJob(1L, lines(line(2L, 5)));
        assertFalse(corrected.isRepeated());
        assertEquals(0, dataStore.getPart(2L).orElseThrow().getQuantityAvailable());
    }

    @Test
    void quantityChangeCreatesADistinctRequest() {
        service.reservePartsForJob(1L, lines(line(1L, 2)));
        ReservationBatch changed = service.reservePartsForJob(1L, lines(line(1L, 1)));

        assertFalse(changed.isRepeated());
        assertEquals(7, dataStore.getPart(1L).orElseThrow().getQuantityAvailable());
        assertEquals(2, service.getReservationsForJob(1L).size());
    }

    private static List<ReservationLineRequest> lines(ReservationLineRequest... lines) {
        return Arrays.asList(lines);
    }

    private static ReservationLineRequest line(long partId, int quantity) {
        ReservationLineRequest line = new ReservationLineRequest();
        line.setPartId(partId);
        line.setQuantity(quantity);
        return line;
    }
}
