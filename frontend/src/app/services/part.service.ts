import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { Part } from '../models/part.model';

@Injectable({ providedIn: 'root' })
export class PartService {
  private readonly baseUrl = environment.apiBaseUrl;

  constructor(private http: HttpClient) {}

  getPart(partId: number): Observable<Part> {
    return this.http.get<Part>(`${this.baseUrl}/parts/${partId}`);
  }
}
