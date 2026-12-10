package com.serviceforge.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.serviceforge.model.Part;
import com.serviceforge.service.PartReservationService;

@RestController
@RequestMapping("/api/parts")
public class PartController {

    private final PartReservationService reservationService;

    public PartController(PartReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @GetMapping("/{partId}")
    public ResponseEntity<Part> getPart(@PathVariable Long partId) {
        return ResponseEntity.ok(reservationService.getPart(partId));
    }
}
