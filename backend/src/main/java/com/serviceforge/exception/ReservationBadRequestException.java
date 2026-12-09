package com.serviceforge.exception;

public class ReservationBadRequestException extends RuntimeException {

    public ReservationBadRequestException(String message) {
        super(message);
    }
}
