package com.serviceforge.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.BookJobRequest;
import com.serviceforge.dto.ReservePartsRequest;
import com.serviceforge.model.Job;
import com.serviceforge.model.PartReservation;
import com.serviceforge.model.ReservationBatch;
import com.serviceforge.model.ReservationResult;
import com.serviceforge.service.PartReservationService;
import com.serviceforge.service.TechnicianAvailabilityService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/jobs")
public class JobController {

    private final TechnicianAvailabilityService availabilityService;
    private final PartReservationService reservationService;

    public JobController(TechnicianAvailabilityService availabilityService,
                         PartReservationService reservationService) {
        this.availabilityService = availabilityService;
        this.reservationService = reservationService;
    }

    @PostMapping
    public ResponseEntity<?> bookJob(@Valid @RequestBody BookJobRequest request) {
        try {
            Job job = availabilityService.bookJob(
                    request.getTechnicianId(),
                    request.getCustomerName(),
                    request.getStartTime(),
                    request.getEndTime());
            return ResponseEntity.status(201).body(job);
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(404).body(new ApiError(e.getMessage()));
        } catch (IllegalStateException e) {
            return ResponseEntity.status(409).body(new ApiError(e.getMessage()));
        }
    }

    @PostMapping("/{jobId}/parts/reservations")
    public ResponseEntity<ReservationBatch> reserveParts(@PathVariable Long jobId,
                                                         @RequestBody ReservePartsRequest request) {
        ReservationResult result = reservationService.reserveParts(jobId, request);
        return ResponseEntity.status(result.created() ? 201 : 200).body(result.batch());
    }

    @GetMapping("/{jobId}/parts/reservations")
    public ResponseEntity<List<PartReservation>> getJobReservations(@PathVariable Long jobId) {
        return ResponseEntity.ok(reservationService.getJobReservations(jobId));
    }
}
