package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.exception.ReservationBadRequestException;
import com.serviceforge.exception.ReservationNotFoundException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ReservationNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(ReservationNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(ReservationBadRequestException.class)
    public ResponseEntity<ApiError> handleReservationBadRequest(ReservationBadRequestException exception) {
        return ResponseEntity.badRequest().body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(MethodArgumentNotValidException exception) {
        boolean quantityIssue = exception.getBindingResult().getFieldErrors().stream()
                .anyMatch(error -> {
                    String field = error.getField();
                    String leafField = field.substring(field.lastIndexOf('.') + 1);
                    return "quantity".equals(leafField);
                });
        if (quantityIssue) {
            return ResponseEntity.badRequest().body(new ApiError("Quantity must be a positive integer"));
        }
        boolean emptyIssue = exception.getBindingResult().getFieldErrors().stream()
                .anyMatch(error -> "reservations".equals(error.getField()));
        if (emptyIssue) {
            return ResponseEntity.badRequest().body(new ApiError("Reservations must not be empty"));
        }
        return ResponseEntity.badRequest().body(new ApiError("Invalid reservation request"));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiError> handleUnreadable(HttpMessageNotReadableException exception) {
        String message = exception.getMessage() == null ? "" : exception.getMessage();
        if (message.contains("quantity") || message.contains("Quantity") || message.contains("Integer")) {
            return ResponseEntity.badRequest().body(new ApiError("Quantity must be a positive integer"));
        }
        return ResponseEntity.badRequest().body(new ApiError("Malformed JSON request"));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiError> handleTypeMismatch(MethodArgumentTypeMismatchException exception) {
        return ResponseEntity.badRequest().body(new ApiError("Invalid numeric id"));
    }
}
