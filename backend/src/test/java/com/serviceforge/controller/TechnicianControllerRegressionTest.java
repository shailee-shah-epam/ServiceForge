package com.serviceforge.controller;

import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Technician;
import com.serviceforge.service.TechnicianAvailabilityService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.test.web.servlet.MockMvc;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = TechnicianController.class)
class TechnicianControllerRegressionTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private TechnicianAvailabilityService availabilityService;

    @Test
    void getTechniciansAndJobsKeepFeature1Statuses() throws Exception {
        Technician technician = new Technician(1L, "Jordan Reyes", "North");
        LocalDateTime start = LocalDateTime.of(2030, 1, 1, 9, 0);
        when(availabilityService.getAllTechnicians()).thenReturn(List.of(technician));
        when(availabilityService.findTechnician(1L)).thenReturn(Optional.of(technician));
        when(availabilityService.getJobsForTechnician(1L)).thenReturn(List.of(
                new Job(1L, 1L, "Test Customer", start, start.plusHours(2), JobStatus.SCHEDULED)));
        when(availabilityService.findTechnician(999L)).thenReturn(Optional.empty());

        mockMvc.perform(get("/api/technicians"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].name").value("Jordan Reyes"));

        mockMvc.perform(get("/api/technicians/1/jobs"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].status").value("SCHEDULED"));

        mockMvc.perform(get("/api/technicians/999/jobs"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("No technician with id 999"));
    }
}
