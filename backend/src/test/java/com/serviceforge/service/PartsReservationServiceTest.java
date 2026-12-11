package com.serviceforge.service;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartLineRequest;
import com.serviceforge.model.PartReservation;

class PartsReservationServiceTest {

    private MockDataStore store;
    private PartsReservationService service;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
        service = new PartsReservationService(store);
    }

    @Test
    void reserveAcceptsValidSingleLine() {
        List<PartReservation> created = service.reserve(1L, List.of(line(1L, 1)));
        assertEquals(1, created.size());
        assertEquals(4, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    @Test
    void reserveRejectsDuplicatePartIdInSameRequest() {
        InvalidReservationException ex = assertThrows(
                InvalidReservationException.class,
                () -> service.reserve(1L, List.of(line(1L, 1), line(1L, 2))));
        assertEquals("Duplicate partId 1 in request", ex.getMessage());
        // Nothing should have been written.
        assertEquals(5, store.findPart(1L).orElseThrow().getQuantityAvailable());
    }

    private static PartLineRequest line(Long partId, int quantity) {
        PartLineRequest l = new PartLineRequest();
        l.setPartId(partId);
        l.setQuantity(quantity);
        return l;
    }
}
