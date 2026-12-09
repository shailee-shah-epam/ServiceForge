package com.serviceforge.model;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ReservationBatch {

    private final Long jobId;
    private final List<PartReservation> reservations;
    private final boolean repeated;

    public ReservationBatch(Long jobId, List<PartReservation> reservations) {
        this(jobId, reservations, false);
    }

    public ReservationBatch(Long jobId, List<PartReservation> reservations, boolean repeated) {
        this.jobId = jobId;
        this.reservations = Collections.unmodifiableList(new ArrayList<>(reservations));
        this.repeated = repeated;
    }

    public Long getJobId() {
        return jobId;
    }

    public List<PartReservation> getReservations() {
        return reservations;
    }

    public boolean isRepeated() {
        return repeated;
    }
}
