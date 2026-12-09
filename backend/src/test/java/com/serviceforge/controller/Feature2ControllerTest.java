package com.serviceforge.controller;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.service.PartReservationService;
import com.serviceforge.service.TechnicianAvailabilityService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class Feature2ControllerTest {

    private MockMvc mvc;
    private MockDataStore dataStore;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
        PartReservationService reservationService = new PartReservationService(dataStore);
        TechnicianAvailabilityService availabilityService = new TechnicianAvailabilityService(dataStore);
        mvc = MockMvcBuilders.standaloneSetup(
                        new PartController(dataStore),
                        new JobController(availabilityService, reservationService))
                .setControllerAdvice(new ApiExceptionHandler())
                .build();
    }

    @Test
    void stockLookupReturnsSeededPartAndUnknownPartReturnsApiError() throws Exception {
        mvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(1))
                .andExpect(jsonPath("$.name").value("Synthetic Filter"))
                .andExpect(jsonPath("$.sku").value("SYN-FLTR-001"))
                .andExpect(jsonPath("$.quantityAvailable").value(10));

        mvc.perform(get("/api/parts/999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }

    @Test
    void successfulPostReturns201ThenIdempotentRepeatReturns200AndNoDuplicate() throws Exception {
        String body = "{\"reservations\":[{\"partId\":1,\"quantity\":2}]}";

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.jobId").value(1))
                .andExpect(jsonPath("$.reservations[0].id").value(1))
                .andExpect(jsonPath("$.reservations[0].sku").value("SYN-FLTR-001"))
                .andExpect(jsonPath("$.reservations[0].quantityReserved").value(2));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reservations.length()").value(1));

        mvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.quantityAvailable").value(8));

        mvc.perform(get("/api/jobs/1/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].id").value(1))
                .andExpect(jsonPath("$[0].quantityReserved").value(2));
    }

    @Test
    void insufficientMixedBatchIsAtomicAndReturnsApiError() throws Exception {
        String body = "{\"reservations\":[{\"partId\":1,\"quantity\":1},{\"partId\":2,\"quantity\":6}]}";

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Insufficient stock for part id 2"));

        mvc.perform(get("/api/parts/1")).andExpect(jsonPath("$.quantityAvailable").value(10));
        mvc.perform(get("/api/parts/2")).andExpect(jsonPath("$.quantityAvailable").value(5));
        mvc.perform(get("/api/jobs/1/parts/reservations"))
                .andExpect(status().isOk()).andExpect(content().json("[]"));
    }

    @Test
    void unknownJobAndUnknownPartReturn404WithoutMutation() throws Exception {
        mvc.perform(post("/api/jobs/999/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1}]}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":999,\"quantity\":1}]}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));

        mvc.perform(get("/api/parts/1")).andExpect(jsonPath("$.quantityAvailable").value(10));
    }

    @Test
    void emptyInvalidDuplicateAndNonNumericRequestsReturn400WithoutMutation() throws Exception {
        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON).content("{\"reservations\":[]}"))
                .andExpect(status().isBadRequest());

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservations must not be empty"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":null}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1},{\"partId\":1,\"quantity\":2}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Duplicate part id 1"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":\"many\"}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mvc.perform(get("/api/parts/1")).andExpect(jsonPath("$.quantityAvailable").value(10));
    }

    @Test
    void reservationListForUnknownOrEmptyJobUsesCorrectStatus() throws Exception {
        mvc.perform(get("/api/jobs/999/parts/reservations"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));

        mvc.perform(get("/api/jobs/2/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(content().json("[]"));
    }

    @Test
    void exactStockBoundaryAndMalformedJsonUseStableApiErrors() throws Exception {
        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":3,\"quantity\":1}]}"))
                .andExpect(status().isCreated());

        mvc.perform(get("/api/parts/3")).andExpect(jsonPath("$.quantityAvailable").value(0));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":["))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").exists());
    }

    @Test
    void nestedMissingOrNullQuantityReturnsExactPositiveIntegerError() throws Exception {
        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":null}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Quantity must be a positive integer"));

        mvc.perform(get("/api/parts/1")).andExpect(jsonPath("$.quantityAvailable").value(10));
    }
}
