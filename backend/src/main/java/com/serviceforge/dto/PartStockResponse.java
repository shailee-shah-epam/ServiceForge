package com.serviceforge.dto;

public class PartStockResponse {

    private final Long partId;
    private final int quantityAvailable;
    private final int quantityReserved;

    public PartStockResponse(Long partId, int quantityAvailable, int quantityReserved) {
        this.partId = partId;
        this.quantityAvailable = quantityAvailable;
        this.quantityReserved = quantityReserved;
    }

    public Long getPartId() {
        return partId;
    }

    public int getQuantityAvailable() {
        return quantityAvailable;
    }

    public int getQuantityReserved() {
        return quantityReserved;
    }
}
