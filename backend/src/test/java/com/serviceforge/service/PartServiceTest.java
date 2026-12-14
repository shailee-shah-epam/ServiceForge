package com.serviceforge.service;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.PartResponse;
import com.serviceforge.dto.PartStockResponse;

class PartServiceTest {

    private MockDataStore dataStore;
    private PartService service;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
        service = new PartService(dataStore);
    }

    @Test
    void seedsThreePartsAtStartup() {
        List<PartResponse> parts = service.getParts(null);

        assertEquals(3, parts.size());
        assertEquals(1L, parts.get(0).getId());
        assertEquals("Brake Pad Set", parts.get(0).getName());
        assertEquals("SF-BRK-001", parts.get(0).getSku());
        assertEquals(10, parts.get(0).getQuantityAvailable());
        assertEquals(0, parts.get(0).getQuantityReserved());
        assertEquals("Oil Filter", parts.get(1).getName());
        assertEquals(5, parts.get(1).getQuantityAvailable());
        assertEquals("Spark Plug", parts.get(2).getName());
        assertEquals(20, parts.get(2).getQuantityAvailable());
    }

    @Test
    void searchMatchesNameOrSkuCaseInsensitively() {
        assertEquals(List.of("Brake Pad Set"), names(service.getParts("brake")));
        assertEquals(List.of("Oil Filter"), names(service.getParts("sf-oil-002")));
        assertEquals(List.of("Spark Plug"), names(service.getParts("SPARK")));
    }

    @Test
    void blankSearchReturnsAllParts() {
        assertEquals(3, service.getParts("").size());
        assertEquals(3, service.getParts("   ").size());
        assertEquals(3, service.getParts(null).size());
    }

    @Test
    void unknownPartStockThrowsNotFound() {
        assertThrows(ResourceNotFoundException.class, () -> service.getPartStock(999L));
    }

    @Test
    void partStockReturnsAvailableAndReserved() {
        PartStockResponse stock = service.getPartStock(2L);

        assertEquals(2L, stock.getPartId());
        assertEquals(5, stock.getQuantityAvailable());
        assertEquals(0, stock.getQuantityReserved());
    }

    private static List<String> names(List<PartResponse> parts) {
        return parts.stream().map(PartResponse::getName).toList();
    }
}
