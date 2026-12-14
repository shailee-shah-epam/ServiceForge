package com.serviceforge.dto;

public class PartResponse {

    private final Long id;
    private final String name;
    private final String sku;
    private final int quantityAvailable;
    private final int quantityReserved;

    public PartResponse(Long id, String name, String sku, int quantityAvailable, int quantityReserved) {
        this.id = id;
        this.name = name;
        this.sku = sku;
        this.quantityAvailable = quantityAvailable;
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

    public int getQuantityAvailable() {
        return quantityAvailable;
    }

    public int getQuantityReserved() {
        return quantityReserved;
    }
}
