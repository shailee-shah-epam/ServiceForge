package com.serviceforge.model;

public class ReservationOperationResult {

    private final ReservationBatch batch;
    private final ReservationOperationOutcome outcome;

    public ReservationOperationResult(ReservationBatch batch, ReservationOperationOutcome outcome) {
        this.batch = batch;
        this.outcome = outcome;
    }

    public ReservationBatch getBatch() {
        return batch;
    }

    public ReservationOperationOutcome getOutcome() {
        return outcome;
    }
}
