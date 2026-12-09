import { HttpClient, HttpResponse } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { map, Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { ReservationBatchResponse, ReservationLineResponse, ReservationOperationView, ReservePartsRequest } from '../models/reservation.model';

@Injectable({ providedIn: 'root' })
export class ReservationService {
  private readonly baseUrl = environment.apiBaseUrl;

  constructor(private http: HttpClient) {}

  reserveParts(jobId: number, request: ReservePartsRequest): Observable<ReservationOperationView> {
    return this.http.post<ReservationBatchResponse>(
      `${this.baseUrl}/jobs/${jobId}/parts/reservations`,
      request,
      { observe: 'response' }
    ).pipe(map((response: HttpResponse<ReservationBatchResponse>) => ({
      batch: response.body as ReservationBatchResponse,
      replayed: response.status === 200
    })));
  }

  listReservations(jobId: number): Observable<ReservationLineResponse[]> {
    return this.http.get<ReservationLineResponse[]>(`${this.baseUrl}/jobs/${jobId}/parts/reservations`);
  }
}
