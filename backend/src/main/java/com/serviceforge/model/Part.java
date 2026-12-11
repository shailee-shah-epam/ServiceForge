package com.serviceforge.model;

public class Part {

    private final Long id;
    private final String sku;
    private final String name;
    private final int quantityAvailable;

    public Part(Long id, String sku, String name, int quantityAvailable) {
        this.id = id;
        this.sku = sku;
        this.name = name;
        this.quantityAvailable = quantityAvailable;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public int getQuantityAvailable() {
        return quantityAvailable;
    }
}
