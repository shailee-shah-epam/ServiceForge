package com.serviceforge.exception;

public class UnknownJobException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    public UnknownJobException(Long jobId) {
        super("No job with id " + jobId);
    }
}
