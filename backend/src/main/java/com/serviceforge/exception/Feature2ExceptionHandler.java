package com.serviceforge.exception;

import java.util.List;
import java.util.regex.Pattern;

import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.exc.MismatchedInputException;
import com.serviceforge.controller.JobController;
import com.serviceforge.controller.PartController;
import com.serviceforge.dto.ApiError;

import jakarta.servlet.http.HttpServletRequest;

/**
 * Maps Feature 2 failures to {@link ApiError}. Feature 1's {@code POST /api/jobs} keeps its own 404/409
 * handling and framework defaults: the body handler re-throws for any route other than the reservation POST.
 */
@RestControllerAdvice(assignableTypes = { PartController.class, JobController.class })
public class Feature2ExceptionHandler {

    static final String MSG_LINES_REQUIRED = "Reservations must contain at least one line";
    static final String MSG_MALFORMED = "Malformed JSON request";
    static final String MSG_QUANTITY_RANGE = "Reservation quantity must be an integer between 1 and 2147483647";

    private static final Pattern RESERVATION_POST = Pattern.compile("^/api/jobs/[^/]+/parts/reservations/?$");

    @ExceptionHandler({ UnknownJobException.class, UnknownPartException.class })
    public ResponseEntity<ApiError> handleNotFound(RuntimeException e) {
        return ResponseEntity.status(404).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler({ InvalidReservationException.class, InsufficientStockException.class })
    public ResponseEntity<ApiError> handleBadRequest(RuntimeException e) {
        return ResponseEntity.status(400).body(new ApiError(e.getMessage()));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiError> handlePathMismatch(MethodArgumentTypeMismatchException e) {
        return ResponseEntity.status(400).body(new ApiError(e.getName() + " must be a positive integer"));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiError> handleUnreadableBody(HttpMessageNotReadableException e, HttpServletRequest request) {
        if (!RESERVATION_POST.matcher(request.getRequestURI()).matches()) {
            throw e;
        }
        return ResponseEntity.status(400).body(new ApiError(unreadableBodyMessage(e)));
    }

    private static String unreadableBodyMessage(HttpMessageNotReadableException e) {
        Throwable cause = e.getCause();
        if (cause == null) {
            return MSG_LINES_REQUIRED;
        }
        if (cause instanceof MismatchedInputException mismatch) {
            List<JsonMappingException.Reference> path = mismatch.getPath();
            if (!path.isEmpty()) {
                String field = path.get(path.size() - 1).getFieldName();
                if ("quantity".equals(field)) {
                    return MSG_QUANTITY_RANGE;
                }
                if (path.size() == 1 && "reservations".equals(field)) {
                    return MSG_LINES_REQUIRED;
                }
            }
        }
        return MSG_MALFORMED;
    }
}
