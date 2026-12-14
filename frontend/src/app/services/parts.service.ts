import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import {
  Part,
  PartStock,
  PartsReservationRequest,
  PartsReservationResponse
} from '../models/part.model';

@Injectable({ providedIn: 'root' })
export class PartsService {

  private readonly baseUrl = environment.apiBaseUrl;

  constructor(private http: HttpClient) {}

  getParts(search?: string): Observable<Part[]> {
    const term = (search ?? '').trim();
    const params = term ? new HttpParams().set('search', term) : undefined;
    return this.http.get<Part[]>(`${this.baseUrl}/parts`, { params });
  }

  getPartStock(partId: number): Observable<PartStock> {
    return this.http.get<PartStock>(`${this.baseUrl}/parts/${partId}/stock`);
  }

  reserveParts(jobId: number, request: PartsReservationRequest): Observable<PartsReservationResponse> {
    return this.http.post<PartsReservationResponse>(`${this.baseUrl}/jobs/${jobId}/parts-reservations`, request);
  }
}
