package com.serviceforge.model;

public class PartReservation {

    private final Long jobId;
    private final Long partId;
    private int quantity;

    public PartReservation(Long jobId, Long partId, int quantity) {
        this.jobId = jobId;
        this.partId = partId;
        this.quantity = quantity;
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

    public void addQuantity(int quantity) {
        this.quantity += quantity;
    }
}
