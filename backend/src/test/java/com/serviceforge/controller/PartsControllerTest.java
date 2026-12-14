package com.serviceforge.controller;

import com.serviceforge.dto.PartResponse;
import com.serviceforge.dto.PartStockResponse;
import com.serviceforge.service.PartService;
import com.serviceforge.service.ResourceNotFoundException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = PartsController.class)
class PartsControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private PartService partService;

    @Test
    void getPartsReturns200WithSeededParts() throws Exception {
        when(partService.getParts(null)).thenReturn(List.of(
                new PartResponse(1L, "Brake Pad Set", "SF-BRK-001", 10, 0)));

        mockMvc.perform(get("/api/parts"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].id").value(1))
                .andExpect(jsonPath("$[0].name").value("Brake Pad Set"))
                .andExpect(jsonPath("$[0].sku").value("SF-BRK-001"))
                .andExpect(jsonPath("$[0].quantityAvailable").value(10))
                .andExpect(jsonPath("$[0].quantityReserved").value(0));
    }

    @Test
    void getPartsPassesSearchToService() throws Exception {
        when(partService.getParts(any())).thenReturn(List.of());

        mockMvc.perform(get("/api/parts").param("search", "oil"))
                .andExpect(status().isOk());

        verify(partService).getParts("oil");
    }

    @Test
    void getPartStockReturns200WithBody() throws Exception {
        when(partService.getPartStock(1L)).thenReturn(new PartStockResponse(1L, 10, 0));

        mockMvc.perform(get("/api/parts/1/stock"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.partId").value(1))
                .andExpect(jsonPath("$.quantityAvailable").value(10))
                .andExpect(jsonPath("$.quantityReserved").value(0));
    }

    @Test
    void unknownPartStockReturns404ApiError() throws Exception {
        when(partService.getPartStock(999L)).thenThrow(new ResourceNotFoundException("No part with id 999"));

        mockMvc.perform(get("/api/parts/999/stock"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }
}
