package com.serviceforge.dto;

public class ReservationLineResponse {

    private final Long id;
    private final String name;
    private final String sku;
    private final Integer quantityReserved;

    public ReservationLineResponse(Long id, String name, String sku, Integer quantityReserved) {
        this.id = id;
        this.name = name;
        this.sku = sku;
        this.quantityReserved = quantityReserved;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getSku() {
        return sku;
    }

    public Integer getQuantityReserved() {
        return quantityReserved;
    }
}
