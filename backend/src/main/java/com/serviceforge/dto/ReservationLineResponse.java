package com.serviceforge.dto;

public class ReservationLineResponse {

    private final Long partId;
    private final String name;
    private final String sku;
    private final Integer quantity;

    public ReservationLineResponse(Long partId, String name, String sku, Integer quantity) {
        this.partId = partId;
        this.name = name;
        this.sku = sku;
        this.quantity = quantity;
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

    public Integer getQuantity() {
        return quantity;
    }
}
