package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.service.PartReservationService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/parts")
public class PartController {

    private final PartReservationService reservationService;

    public PartController(PartReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @GetMapping("/{partId}")
    public ResponseEntity<?> getPart(@PathVariable Long partId) {
        return reservationService.getPart(partId)
                .map(part -> ResponseEntity.ok().body((Object) part))
                .orElseGet(() -> ResponseEntity.status(HttpStatus.NOT_FOUND)
                        .body(new ApiError("No part with id " + partId)));
    }
}
