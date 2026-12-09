package com.serviceforge.model;

public class Part {

    private final Long id;
    private final String name;
    private final String sku;
    private int quantityAvailable;

    public Part(Long id, String name, String sku, int quantityAvailable) {
        this.id = id;
        this.name = name;
        this.sku = sku;
        this.quantityAvailable = quantityAvailable;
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

    public void setQuantityAvailable(int quantityAvailable) {
        this.quantityAvailable = quantityAvailable;
    }
}
