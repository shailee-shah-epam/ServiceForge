import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { Part } from '../models/part.model';
import { ReservationBatch, ReservationLine, ReservePartsRequest } from '../models/reservation.model';

@Injectable({ providedIn: 'root' })
export class PartsReservationService {

  private readonly baseUrl = environment.apiBaseUrl;

  constructor(private http: HttpClient) {}

  getPart(partId: number): Observable<Part> {
    return this.http.get<Part>(`${this.baseUrl}/parts/${partId}`);
  }

  reserveParts(jobId: number, request: ReservePartsRequest): Observable<ReservationBatch> {
    return this.http.post<ReservationBatch>(`${this.baseUrl}/jobs/${jobId}/parts/reservations`, request);
  }

  getJobReservations(jobId: number): Observable<ReservationLine[]> {
    return this.http.get<ReservationLine[]>(`${this.baseUrl}/jobs/${jobId}/parts/reservations`);
  }
}
