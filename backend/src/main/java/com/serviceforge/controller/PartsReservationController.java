package com.serviceforge.controller;

import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.ReservePartsRequest;
import com.serviceforge.model.PartReservation;
import com.serviceforge.service.InvalidReservationException;
import com.serviceforge.service.PartsReservationService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/jobs/{jobId}/parts-reservations")
public class PartsReservationController {

    private final PartsReservationService reservationService;

    public PartsReservationController(PartsReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping
    public ResponseEntity<List<PartReservation>> reserve(
            @PathVariable Long jobId,
            @Valid @RequestBody ReservePartsRequest request) {
        List<PartReservation> created = reservationService.reserve(jobId, request.getParts());
        return ResponseEntity.status(201).body(created);
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> handleNotFound(IllegalArgumentException e) {
        return ResponseEntity.status(404).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<ApiError> handleConflict(IllegalStateException e) {
        return ResponseEntity.status(409).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(InvalidReservationException.class)
    public ResponseEntity<ApiError> handleInvalid(InvalidReservationException e) {
        return ResponseEntity.status(400).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiError> handleBadId(MethodArgumentTypeMismatchException e) {
        return ResponseEntity.status(400).body(new ApiError("Invalid " + e.getName() + ": " + e.getValue()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException e) {
        String message = e.getBindingResult().getFieldErrors().stream()
                .findFirst()
                .map(fe -> fe.getField() + " " + fe.getDefaultMessage())
                .orElse("Invalid request body");
        return ResponseEntity.status(400).body(new ApiError(message));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiError> handleUnreadable(HttpMessageNotReadableException e) {
        return ResponseEntity.status(400).body(new ApiError("Malformed request body"));
    }
}
