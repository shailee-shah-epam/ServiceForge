package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.BookJobRequest;
import com.serviceforge.dto.ReservationLineResponse;
import com.serviceforge.dto.ReservationBatchResponse;
import com.serviceforge.dto.ReservePartsRequest;
import com.serviceforge.model.Job;
import com.serviceforge.model.ReservationOperationOutcome;
import com.serviceforge.model.ReservationOperationResult;
import com.serviceforge.service.PartReservationService;
import com.serviceforge.service.TechnicianAvailabilityService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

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
            return ResponseEntity.status(HttpStatus.CREATED).body(job);
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(new ApiError(e.getMessage()));
        } catch (IllegalStateException e) {
            return ResponseEntity.status(HttpStatus.CONFLICT).body(new ApiError(e.getMessage()));
        }
    }

    @PostMapping("/{jobId}/parts/reservations")
    public ResponseEntity<ReservationBatchResponse> reserveParts(
            @PathVariable Long jobId,
            @Valid @RequestBody ReservePartsRequest request) {
        ReservationOperationResult result = reservationService.reserveParts(jobId, request);
        HttpStatus status = result.getOutcome() == ReservationOperationOutcome.REPLAYED
                ? HttpStatus.OK
                : HttpStatus.CREATED;
        return ResponseEntity.status(status).body(reservationService.toBatchResponse(result.getBatch()));
    }

    @GetMapping("/{jobId}/parts/reservations")
    public ResponseEntity<List<ReservationLineResponse>> getReservations(@PathVariable Long jobId) {
        return ResponseEntity.ok(reservationService.getReservations(jobId));
    }
}
