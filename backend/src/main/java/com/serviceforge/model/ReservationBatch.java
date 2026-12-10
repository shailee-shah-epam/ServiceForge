package com.serviceforge.model;

import java.util.List;

public final class ReservationBatch {

    private final Long id;
    private final Long jobId;
    private final List<PartReservation> reservations;

    public ReservationBatch(Long id, Long jobId, List<PartReservation> reservations) {
        this.id = id;
        this.jobId = jobId;
        this.reservations = List.copyOf(reservations);
    }

    public Long getId() {
        return id;
    }

    public Long getJobId() {
        return jobId;
    }

    public List<PartReservation> getReservations() {
        return reservations;
    }
}
