package com.serviceforge.model;

public final class PartReservation {

    private final Long partId;
    private final String name;
    private final String sku;
    private final int quantity;

    public PartReservation(Long partId, String name, String sku, int quantity) {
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

    public int getQuantity() {
        return quantity;
    }
}
