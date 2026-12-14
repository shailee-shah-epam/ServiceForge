package com.serviceforge.controller;

import com.serviceforge.dto.PartReservationLineResponse;
import com.serviceforge.dto.PartsReservationResponse;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.service.ConflictException;
import com.serviceforge.service.InvalidRequestException;
import com.serviceforge.service.PartsReservationService;
import com.serviceforge.service.ReservationApplyException;
import com.serviceforge.service.ResourceNotFoundException;
import com.serviceforge.service.TechnicianAvailabilityService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDateTime;
import java.util.List;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = {PartsReservationController.class, JobController.class})
class PartsReservationControllerTest {

    private static final String RESERVATION_PATH = "/api/jobs/1/parts-reservations";

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private PartsReservationService reservationService;

    @MockBean
    private TechnicianAvailabilityService availabilityService;

    @Test
    void validReservationReturns201WithBody() throws Exception {
        when(reservationService.reserve(eq(1L), any())).thenReturn(new PartsReservationResponse(1L,
                List.of(new PartReservationLineResponse(1L, 3, 3))));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":3}]}")
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.jobId").value(1))
                .andExpect(jsonPath("$.reservations[0].partId").value(1))
                .andExpect(jsonPath("$.reservations[0].quantityAdded").value(3))
                .andExpect(jsonPath("$.reservations[0].quantityReservedForJob").value(3));
    }

    @Test
    void unknownJobReturns404ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ResourceNotFoundException("No job with id 1"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":1}]}")
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 1"));
    }

    @Test
    void completedJobReturns409ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ConflictException("Job 1 is COMPLETED; only SCHEDULED jobs can reserve parts"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":1}]}")
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.message").isNotEmpty());
    }

    @Test
    void unknownPartReturns404ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ResourceNotFoundException("No part with id 999"));

        perform("{\"parts\":[{\"partId\":999,\"quantity\":1}]}")
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }

    @Test
    void stockAndCapReturn409ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ConflictException("Insufficient stock for part 2: requested 6, available 5"));

        perform("{\"parts\":[{\"partId\":2,\"quantity\":6}]}")
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.message").value("Insufficient stock for part 2: requested 6, available 5"));

        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ConflictException("Line for part 3 requests 11 units; the limit is 10 per line"));

        perform("{\"parts\":[{\"partId\":3,\"quantity\":11}]}")
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.message").value("Line for part 3 requests 11 units; the limit is 10 per line"));
    }

    @Test
    void duplicatePartReturns400ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new InvalidRequestException("part 1 is listed more than once"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":1},{\"partId\":1,\"quantity\":2}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("part 1 is listed more than once"));
    }

    @Test
    void zeroNegativeOrMissingQuantityReturns400() throws Exception {
        perform("{\"parts\":[{\"partId\":1,\"quantity\":0}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("parts[0].quantity must be at least 1"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":-1}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("parts[0].quantity must be at least 1"));

        perform("{\"parts\":[{\"partId\":1}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("parts[0].quantity is required"));
    }

    @Test
    void emptyPartsListReturns400() throws Exception {
        perform("{\"parts\":[]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("parts must contain at least one entry"));
    }

    @Test
    void nullPartsEntryReturns400() throws Exception {
        perform("{\"parts\":[null]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("parts[0] entry is required"));
    }

    @Test
    void fractionalQuantityReturns400() throws Exception {
        for (String quantity : List.of("2.5", "2.0", "1e2", "\"2.5\"")) {
            perform("{\"parts\":[{\"partId\":1,\"quantity\":" + quantity + "}]}")
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.message").value("request body is malformed"));
        }
    }

    @Test
    void fractionalPartIdReturns400() throws Exception {
        for (String partId : List.of("2.5", "2.0", "1e2", "\"2.5\"")) {
            perform("{\"parts\":[{\"partId\":" + partId + ",\"quantity\":1}]}")
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.message").value("request body is malformed"));
        }
    }

    @Test
    void stringQuantityReturns400() throws Exception {
        perform("{\"parts\":[{\"partId\":1,\"quantity\":\"3\"}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("request body is malformed"));
    }

    @Test
    void nonIntegerOrOutOfRangeQuantityReturns400() throws Exception {
        perform("{\"parts\":[{\"partId\":1,\"quantity\":true}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("request body is malformed"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":2147483648}]}")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("request body is malformed"));
    }

    @Test
    void malformedJsonReturns400() throws Exception {
        perform("{\"parts\":[")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("request body is malformed"));
    }

    @Test
    void applyFailureReturns500ApiError() throws Exception {
        when(reservationService.reserve(eq(1L), any()))
                .thenThrow(new ReservationApplyException("parts reservation could not be applied; no stock was changed"));

        perform("{\"parts\":[{\"partId\":1,\"quantity\":2},{\"partId\":2,\"quantity\":1}]}")
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.message").value("parts reservation could not be applied; no stock was changed"));
    }

    @Test
    void postJobsStillReturnsFeature1Statuses() throws Exception {
        LocalDateTime start = LocalDateTime.of(2030, 1, 1, 9, 0);
        LocalDateTime end = start.plusHours(1);
        String bookingBody = "{\"technicianId\":1,\"customerName\":\"Test Customer\","
                + "\"startTime\":\"2030-01-01T09:00:00\",\"endTime\":\"2030-01-01T10:00:00\"}";

        when(availabilityService.bookJob(eq(1L), any(), any(), any()))
                .thenReturn(new Job(10L, 1L, "Test Customer", start, end, JobStatus.SCHEDULED));
        mockMvc.perform(post("/api/jobs").contentType(MediaType.APPLICATION_JSON).content(bookingBody))
                .andExpect(status().isCreated());

        when(availabilityService.bookJob(eq(1L), any(), any(), any()))
                .thenThrow(new IllegalStateException("Technician Jordan Reyes already has a job at " + start));
        mockMvc.perform(post("/api/jobs").contentType(MediaType.APPLICATION_JSON).content(bookingBody))
                .andExpect(status().isConflict());

        when(availabilityService.bookJob(eq(999L), any(), any(), any()))
                .thenThrow(new IllegalArgumentException("No technician with id 999"));
        mockMvc.perform(post("/api/jobs").contentType(MediaType.APPLICATION_JSON)
                        .content(bookingBody.replace("\"technicianId\":1", "\"technicianId\":999")))
                .andExpect(status().isNotFound());
    }

    private org.springframework.test.web.servlet.ResultActions perform(String json) throws Exception {
        return mockMvc.perform(post(RESERVATION_PATH)
                .contentType(MediaType.APPLICATION_JSON)
                .content(json));
    }
}
