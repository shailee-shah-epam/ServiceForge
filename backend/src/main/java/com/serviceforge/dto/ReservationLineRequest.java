package com.serviceforge.dto;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public class ReservationLineRequest {

    private Long partId;
    private Long quantity;

    public ReservationLineRequest() {
    }

    public ReservationLineRequest(Long partId, Long quantity) {
        this.partId = partId;
        this.quantity = quantity;
    }

    public Long getPartId() {
        return partId;
    }

    @JsonDeserialize(using = StrictIntegerDeserializer.class)
    public void setPartId(Long partId) {
        this.partId = partId;
    }

    public Long getQuantity() {
        return quantity;
    }

    @JsonDeserialize(using = StrictIntegerDeserializer.class)
    public void setQuantity(Long quantity) {
        this.quantity = quantity;
    }
}
