package com.serviceforge.model;

public class PartReservation {

    private final Long reservationId;
    private final Long jobId;
    private final Long partId;
    private final int quantity;

    public PartReservation(Long reservationId, Long jobId, Long partId, int quantity) {
        this.reservationId = reservationId;
        this.jobId = jobId;
        this.partId = partId;
        this.quantity = quantity;
    }

    public Long getReservationId() {
        return reservationId;
    }

    public Long getJobId() {
        return jobId;
    }

    public Long getPartId() {
        return partId;
    }

    public int getQuantity() {
        return quantity;
    }
}
