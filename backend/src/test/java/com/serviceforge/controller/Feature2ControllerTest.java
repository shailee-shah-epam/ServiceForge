package com.serviceforge.controller;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.BEFORE_EACH_TEST_METHOD)
class Feature2ControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Test
    void getPartReturnsSeededStock() throws Exception {
        mockMvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(1))
                .andExpect(jsonPath("$.name").value("Synthetic Brake Pad"))
                .andExpect(jsonPath("$.sku").value("SBP-001"))
                .andExpect(jsonPath("$.quantityAvailable").value(12));
    }

    @Test
    void getPartUnknownReturns404WithApiError() throws Exception {
        mockMvc.perform(get("/api/parts/999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));
    }

    @Test
    void getPartInvalidPathReturns400WithApiError() throws Exception {
        mockMvc.perform(get("/api/parts/not-a-number"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("partId must be a positive integer"));
    }

    @Test
    void successfulReservationDecrementsStockAndAppearsInJobList() throws Exception {
        String body = """
                {"reservations":[{"partId":1,"quantity":2},{"partId":2,"quantity":1}]}
                """;

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.jobId").value(1))
                .andExpect(jsonPath("$.reservations.length()").value(2));

        mockMvc.perform(get("/api/parts/1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.quantityAvailable").value(10));

        mockMvc.perform(get("/api/jobs/1/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].partId").exists())
                .andExpect(jsonPath("$[0].name").exists())
                .andExpect(jsonPath("$[0].sku").exists())
                .andExpect(jsonPath("$[0].quantity").exists());
    }

    @Test
    void insufficientLineRollsBackEntireBatch() throws Exception {
        int beforePart1 = partQuantity(1);
        int beforePart2 = partQuantity(2);
        int beforeLines = reservationCount(1);

        String body = """
                {"reservations":[{"partId":1,"quantity":1},{"partId":2,"quantity":999}]}
                """;

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message", containsString("Insufficient stock for part id 2")));

        assertPartAndReservationState(1, beforePart1, beforeLines);
        assertPartQuantity(2, beforePart2);
    }

    @Test
    void unknownJobOrPartReturns404WithoutMutation() throws Exception {
        int beforePart1 = partQuantity(1);
        int beforeLines = reservationCount(1);

        mockMvc.perform(post("/api/jobs/999/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{" + "\"reservations\":[{\"partId\":1,\"quantity\":1}]" + "}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{" + "\"reservations\":[{\"partId\":999,\"quantity\":1}]" + "}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No part with id 999"));

        assertPartAndReservationState(1, beforePart1, beforeLines);
    }

    @Test
    void invalidReservationShapesReturn400WithoutMutation() throws Exception {
        int beforePart1 = partQuantity(1);
        int beforeLines = reservationCount(1);

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservations must contain at least one line"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservations must contain at least one line"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[null]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservation line must not be null"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservation quantity is required"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":0}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservation quantity must be greater than zero for part id 1"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1},{\"partId\":1,\"quantity\":2}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Duplicate part id 1 in reservation request"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":{\"partId\":1,\"quantity\":1}}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservations must contain at least one line"));

        assertPartAndReservationState(1, beforePart1, beforeLines);
    }

    @Test
    void exactRetryReturns200WithoutDuplicateDecrementOrLines() throws Exception {
        String body = "{\"reservations\":[{\"partId\":1,\"quantity\":2}]}";
        long firstBatchId = reservationPost("/api/jobs/1/parts/reservations", body).batchId;

        ReservationPostResult retry = reservationPost("/api/jobs/1/parts/reservations", body);

        org.junit.jupiter.api.Assertions.assertEquals(200, retry.status);
        org.junit.jupiter.api.Assertions.assertEquals(firstBatchId, retry.batchId.longValue());
        assertPartQuantity(1, 10);
        org.junit.jupiter.api.Assertions.assertEquals(1, reservationCount(1));
    }

    @Test
    void knownJobWithoutReservationsReturnsEmptyArray() throws Exception {
        mockMvc.perform(get("/api/jobs/3/parts/reservations"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void unknownJobReservationListReturns404() throws Exception {
        mockMvc.perform(get("/api/jobs/999/parts/reservations"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No job with id 999"));
    }

    @Test
    void strictNumericParsingRejectsFractionalValues() throws Exception {
        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1,\"quantity\":1.5}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Reservation quantity must be an integer between 1 and 2147483647"));

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reservations\":[{\"partId\":1.5,\"quantity\":1}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Malformed JSON request"));
    }

    @Test
    void oversizedBodyIsRejectedWithStableErrorMessage() throws Exception {
        StringBuilder payload = new StringBuilder("{\"reservations\":[");
        String line = "{\"partId\":1,\"quantity\":1},";
        while (payload.length() < 20000) {
            payload.append(line);
        }
        payload.append("{\"partId\":2,\"quantity\":1}]}");

        mockMvc.perform(post("/api/jobs/1/parts/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(payload.toString()))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Malformed JSON request"));
    }

    @Test
    void concurrentIdenticalPostsProduceCreatedAndRetryWithSingleBatch() throws Exception {
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<ReservationPostResult> f1 = executor.submit(postTask(start, 1, "{\"reservations\":[{\"partId\":3,\"quantity\":20}]}"));
            Future<ReservationPostResult> f2 = executor.submit(postTask(start, 1, "{\"reservations\":[{\"partId\":3,\"quantity\":20}]}"));
            start.countDown();

            ReservationPostResult r1 = f1.get(10, TimeUnit.SECONDS);
            ReservationPostResult r2 = f2.get(10, TimeUnit.SECONDS);

            Set<Integer> statuses = new HashSet<>(List.of(r1.status, r2.status));
            org.junit.jupiter.api.Assertions.assertEquals(Set.of(200, 201), statuses);
            org.junit.jupiter.api.Assertions.assertEquals(r1.batchId, r2.batchId);
            assertPartQuantity(3, 0);
            org.junit.jupiter.api.Assertions.assertEquals(1, reservationCount(1));
        } finally {
            executor.shutdownNow();
        }
    }

    @Test
    void concurrentDifferentPostsCannotOversubscribeStock() throws Exception {
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<ReservationPostResult> f1 = executor.submit(postTask(start, 1, "{\"reservations\":[{\"partId\":2,\"quantity\":6}]}"));
            Future<ReservationPostResult> f2 = executor.submit(postTask(start, 2, "{\"reservations\":[{\"partId\":2,\"quantity\":6}]}"));
            start.countDown();

            ReservationPostResult r1 = f1.get(10, TimeUnit.SECONDS);
            ReservationPostResult r2 = f2.get(10, TimeUnit.SECONDS);
            List<Integer> statuses = new ArrayList<>(List.of(r1.status, r2.status));
            statuses.sort(Integer::compareTo);

            org.junit.jupiter.api.Assertions.assertEquals(List.of(201, 400), statuses);
            assertPartQuantity(2, 2);
            int totalLines = reservationCount(1) + reservationCount(2);
            org.junit.jupiter.api.Assertions.assertEquals(1, totalLines);
        } finally {
            executor.shutdownNow();
        }
    }

    private Callable<ReservationPostResult> postTask(CountDownLatch start, int jobId, String body) {
        return () -> {
            start.await(5, TimeUnit.SECONDS);
            return reservationPost("/api/jobs/" + jobId + "/parts/reservations", body);
        };
    }

    private void assertPartAndReservationState(int jobId, int expectedPart1Qty, int expectedLines) throws Exception {
        assertPartQuantity(1, expectedPart1Qty);
        org.junit.jupiter.api.Assertions.assertEquals(expectedLines, reservationCount(jobId));
    }

    private void assertPartQuantity(int partId, int expected) throws Exception {
        org.junit.jupiter.api.Assertions.assertEquals(expected, partQuantity(partId));
    }

    private int partQuantity(int partId) throws Exception {
        MvcResult result = mockMvc.perform(get("/api/parts/" + partId))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode node = objectMapper.readTree(result.getResponse().getContentAsString());
        return node.get("quantityAvailable").asInt();
    }

    private int reservationCount(int jobId) throws Exception {
        MvcResult result = mockMvc.perform(get("/api/jobs/" + jobId + "/parts/reservations"))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString()).size();
    }

    private ReservationPostResult reservationPost(String path, String body) throws Exception {
        MvcResult result = mockMvc.perform(post(path)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andReturn();

        int status = result.getResponse().getStatus();
        Long batchId = null;
        if (status == 200 || status == 201) {
            batchId = objectMapper.readTree(result.getResponse().getContentAsString()).get("id").asLong();
        }
        return new ReservationPostResult(status, batchId);
    }

    private record ReservationPostResult(int status, Long batchId) {
    }
}