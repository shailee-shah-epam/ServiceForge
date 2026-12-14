export interface Part {
  id: number;
  name: string;
  sku: string;
  quantityAvailable: number;
  quantityReserved: number;
}

export interface PartStock {
  partId: number;
  quantityAvailable: number;
  quantityReserved: number;
}

export interface PartsReservationLine {
  partId: number;
  quantity: number;
}

export interface PartsReservationRequest {
  parts: PartsReservationLine[];
}

export interface PartsReservationLineResult {
  partId: number;
  quantityAdded: number;
  quantityReservedForJob: number;
}

export interface PartsReservationResponse {
  jobId: number;
  reservations: PartsReservationLineResult[];
}
