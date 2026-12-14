package com.serviceforge.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.serviceforge.dto.PartsReservationRequest;
import com.serviceforge.dto.PartsReservationResponse;
import com.serviceforge.service.PartsReservationService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/jobs")
public class PartsReservationController {

    private final PartsReservationService reservationService;

    public PartsReservationController(PartsReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping("/{jobId}/parts-reservations")
    public ResponseEntity<PartsReservationResponse> reserveParts(
            @PathVariable("jobId") Long jobId,
            @Valid @RequestBody PartsReservationRequest request) {
        return ResponseEntity.status(201).body(reservationService.reserve(jobId, request));
    }
}
