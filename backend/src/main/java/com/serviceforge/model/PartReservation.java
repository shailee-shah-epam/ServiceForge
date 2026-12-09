package com.serviceforge.model;

public class PartReservation {

    private final Long jobId;
    private final Long partId;
    private final String name;
    private final String sku;
    private final int quantityReserved;

    public PartReservation(Long jobId, Long partId, String name, String sku, int quantityReserved) {
        this.jobId = jobId;
        this.partId = partId;
        this.name = name;
        this.sku = sku;
        this.quantityReserved = quantityReserved;
    }

    public Long getJobId() {
        return jobId;
    }

    public Long getPartId() {
        return partId;
    }

    public String getName() {
        return name;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantityReserved() {
        return quantityReserved;
    }
}
