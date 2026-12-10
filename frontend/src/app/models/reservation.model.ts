export interface ReservationLineRequest {
  partId: number | null;
  quantity: number | null;
}

export interface ReservePartsRequest {
  reservations: ReservationLineRequest[];
}

export interface ReservationLine {
  partId: number;
  name: string;
  sku: string;
  quantity: number;
}

export interface ReservationBatch {
  id: number;
  jobId: number;
  reservations: ReservationLine[];
}
