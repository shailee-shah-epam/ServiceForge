export interface ReservationLineRequest {
  partId: number;
  quantity: number;
}

export interface ReservePartsRequest {
  reservations: ReservationLineRequest[];
}

export interface ReservationLineResponse {
  partId: number;
  name: string;
  sku: string;
  quantity: number;
}

export interface ReservationBatchResponse {
  jobId: number;
  reservations: ReservationLineResponse[];
}

export interface ReservationOperationView {
  batch: ReservationBatchResponse;
  replayed: boolean;
}
