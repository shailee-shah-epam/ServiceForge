package com.serviceforge.exception;

public class InsufficientStockException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    public InsufficientStockException(Long partId, long requested, int available) {
        super("Insufficient stock for part id " + partId + ": requested " + requested + ", available " + available);
    }
}
