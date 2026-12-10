package com.serviceforge.exception;

public class UnknownPartException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    public UnknownPartException(Long partId) {
        super("No part with id " + partId);
    }
}
