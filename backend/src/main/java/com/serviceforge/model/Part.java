package com.serviceforge.model;

/**
 * Immutable stock snapshot; the store replaces an instance on each decrement so callers can never mutate backing stock.
 */
public final class Part {

    private final Long id;
    private final String name;
    private final String sku;
    private final int quantityAvailable;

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

    public Part withQuantityAvailable(int newQuantityAvailable) {
        return new Part(id, name, sku, newQuantityAvailable);
    }
}
