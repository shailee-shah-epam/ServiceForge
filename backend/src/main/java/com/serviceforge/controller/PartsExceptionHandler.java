package com.serviceforge.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import com.serviceforge.dto.ApiError;
import com.serviceforge.service.ConflictException;
import com.serviceforge.service.InvalidRequestException;
import com.serviceforge.service.ReservationApplyException;
import com.serviceforge.service.ResourceNotFoundException;

@RestControllerAdvice(assignableTypes = {PartsController.class, PartsReservationController.class})
public class PartsExceptionHandler {

    @ExceptionHandler(ResourceNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(ResourceNotFoundException e) {
        return ResponseEntity.status(404).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(ConflictException.class)
    public ResponseEntity<ApiError> handleConflict(ConflictException e) {
        return ResponseEntity.status(409).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(InvalidRequestException.class)
    public ResponseEntity<ApiError> handleInvalidRequest(InvalidRequestException e) {
        return ResponseEntity.status(400).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(ReservationApplyException.class)
    public ResponseEntity<ApiError> handleApplyFailure(ReservationApplyException e) {
        return ResponseEntity.status(500).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException e) {
        if (e.getBindingResult().getFieldErrors().isEmpty()) {
            return ResponseEntity.status(400).body(new ApiError("request is invalid"));
        }
        FieldError error = e.getBindingResult().getFieldErrors().get(0);
        return ResponseEntity.status(400).body(new ApiError(error.getField() + " " + error.getDefaultMessage()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiError> handleUnreadableBody(HttpMessageNotReadableException e) {
        return ResponseEntity.status(400).body(new ApiError("request body is malformed"));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiError> handleTypeMismatch(MethodArgumentTypeMismatchException e) {
        return ResponseEntity.status(400).body(new ApiError(e.getName() + " must be a number"));
    }
}
