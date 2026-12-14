package com.serviceforge.model;

public class Part {

    private final Long id;
    private final String name;
    private final String sku;
    private int quantityAvailable;
    private int quantityReserved;

    public Part(Long id, String name, String sku, int quantityAvailable) {
        this.id = id;
        this.name = name;
        this.sku = sku;
        this.quantityAvailable = quantityAvailable;
        this.quantityReserved = 0;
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

    public void moveAvailableToReserved(int quantity) {
        if (quantity < 1 || quantity > quantityAvailable) {
            throw new IllegalStateException(
                    "Cannot reserve " + quantity + " of part " + id + "; available " + quantityAvailable);
        }
        quantityAvailable -= quantity;
        quantityReserved += quantity;
    }

    public void undoMoveAvailableToReserved(int quantity) {
        quantityAvailable += quantity;
        quantityReserved -= quantity;
    }
}
