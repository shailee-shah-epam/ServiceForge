package com.serviceforge.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.model.Part;

class PartServiceTest {

    private PartService service;

    @BeforeEach
    void setUp() {
        MockDataStore store = new MockDataStore();
        store.seed();
        service = new PartService(store);
    }

    @Test
    void findPartReturnsSeededPart() {
        Part p = service.findPart(1L);
        assertEquals("SKU-WIDGET-A", p.getSku());
    }

    @Test
    void findPartThrowsForUnknownId() {
        IllegalArgumentException ex = assertThrows(
                IllegalArgumentException.class, () -> service.findPart(999L));
        assertEquals("No part with id 999", ex.getMessage());
    }
}
