package com.serviceforge.dto;

public class PartReservationLineResponse {

    private final Long partId;
    private final int quantityAdded;
    private final int quantityReservedForJob;

    public PartReservationLineResponse(Long partId, int quantityAdded, int quantityReservedForJob) {
        this.partId = partId;
        this.quantityAdded = quantityAdded;
        this.quantityReservedForJob = quantityReservedForJob;
    }

    public Long getPartId() {
        return partId;
    }

    public int getQuantityAdded() {
        return quantityAdded;
    }

    public int getQuantityReservedForJob() {
        return quantityReservedForJob;
    }
}
