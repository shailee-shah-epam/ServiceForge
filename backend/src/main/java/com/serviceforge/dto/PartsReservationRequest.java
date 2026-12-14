package com.serviceforge.dto;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

public class PartsReservationRequest {

    @NotEmpty(message = "must contain at least one entry")
    @Valid
    private List<@NotNull(message = "entry is required") PartReservationLineRequest> parts;

    public List<PartReservationLineRequest> getParts() {
        return parts;
    }

    public void setParts(List<PartReservationLineRequest> parts) {
        this.parts = parts;
    }
}
