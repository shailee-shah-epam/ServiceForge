package com.serviceforge.dto;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;

public class ReservePartsRequest {

    @NotEmpty
    @Valid
    private List<PartLineRequest> parts;

    public List<PartLineRequest> getParts() {
        return parts;
    }

    public void setParts(List<PartLineRequest> parts) {
        this.parts = parts;
    }
}
