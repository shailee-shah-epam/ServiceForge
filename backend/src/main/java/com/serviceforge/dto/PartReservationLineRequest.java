package com.serviceforge.dto;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public class PartReservationLineRequest {

    @JsonDeserialize(using = StrictLongDeserializer.class)
    @NotNull(message = "is required")
    private Long partId;

    // No upper bound here: the 10-unit cap is checked by the service (409).
    @JsonDeserialize(using = StrictIntegerDeserializer.class)
    @NotNull(message = "is required")
    @Min(value = 1, message = "must be at least 1")
    private Integer quantity;

    public Long getPartId() {
        return partId;
    }

    public void setPartId(Long partId) {
        this.partId = partId;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
