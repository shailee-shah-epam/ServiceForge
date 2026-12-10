package com.serviceforge.model;

/** Outcome of a reservation request; {@code created} is false for an exact retry of an earlier success. */
public record ReservationResult(ReservationBatch batch, boolean created) {
}
