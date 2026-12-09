package com.serviceforge.controller;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class Feature2ControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void stockLookupSuccessAndUnknownPart() throws Exception {
        mockMvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(1))
                .andExpect(jsonPath("$.name").value("Synthetic Filter"))
                .andExpect(jsonPath("$.sku").value("SYN-FLT-001"))
                .andExpect(jsonPath("$.quantityAvailable").value(10));

        mockMvc.perform(get("/api/parts/999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }

    @Test
    void createAndReplayReservation() throws Exception {
        String body = "{\"reservations\":[{\"partId\":1,\"quantity\":2}]}";

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.jobId").value(1))
                .andExpect(jsonPath("$.reservations[0].partId").value(1))
                .andExpect(jsonPath("$.reservations[0].name").value("Synthetic Filter"))
                .andExpect(jsonPath("$.reservations[0].sku").value("SYN-FLT-001"))
                .andExpect(jsonPath("$.reservations[0].quantity").value(2))
                .andExpect(jsonPath("$.reservations[0].id").doesNotExist())
                .andExpect(jsonPath("$.reservations[0].quantityReserved").doesNotExist());

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reservations[0].partId").value(1))
                .andExpect(jsonPath("$.reservations[0].quantity").value(2))
                .andExpect(jsonPath("$.reservations[0].id").doesNotExist())
                .andExpect(jsonPath("$.reservations[0].quantityReserved").doesNotExist());

        mockMvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.quantityAvailable").value(8));

        mockMvc.perform(get("/api/jobs/1/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].partId").value(1))
                .andExpect(jsonPath("$[0].name").value("Synthetic Filter"))
                .andExpect(jsonPath("$[0].sku").value("SYN-FLT-001"))
                .andExpect(jsonPath("$[0].quantity").value(2))
                .andExpect(jsonPath("$[0].id").doesNotExist())
                .andExpect(jsonPath("$[0].quantityReserved").doesNotExist());
    }

    @Test
    void atomicFailureUnknownTargetAndValidationReturnErrorBodies() throws Exception {
        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":6},{\"partId\":2,\"quantity\":9}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").exists());

        mockMvc.perform(post("/api/jobs/999/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1}]}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":999,\"quantity\":1}]}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").exists());

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":0}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1},{\"partId\":1,\"quantity\":2}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Duplicate partId is not allowed"));
    }

    @Test
    void listReservationsAndUnknownJobBehavior() throws Exception {
        mockMvc.perform(get("/api/jobs/1/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());

        mockMvc.perform(get("/api/jobs/999/parts/reservations"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));
    }
}
