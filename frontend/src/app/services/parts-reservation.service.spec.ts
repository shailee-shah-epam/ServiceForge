import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';

import { PartsReservationService } from './parts-reservation.service';
import { environment } from '../../environments/environment';

describe('PartsReservationService', () => {
  let service: PartsReservationService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [PartsReservationService]
    });
    service = TestBed.inject(PartsReservationService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('calls GET /parts/{partId}', () => {
    service.getPart(1).subscribe(part => {
      expect(part.id).toBe(1);
      expect(part.name).toBe('Synthetic Brake Pad');
    });

    const req = httpMock.expectOne(`${environment.apiBaseUrl}/parts/1`);
    expect(req.request.method).toBe('GET');
    req.flush({ id: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantityAvailable: 12 });
  });

  it('calls POST /jobs/{jobId}/parts/reservations', () => {
    const payload = { reservations: [{ partId: 1, quantity: 2 }] };
    service.reserveParts(1, payload).subscribe(batch => {
      expect(batch.id).toBe(10);
      expect(batch.jobId).toBe(1);
      expect(batch.reservations.length).toBe(1);
    });

    const req = httpMock.expectOne(`${environment.apiBaseUrl}/jobs/1/parts/reservations`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(payload);
    req.flush({
      id: 10,
      jobId: 1,
      reservations: [{ partId: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantity: 2 }]
    });
  });

  it('calls GET /jobs/{jobId}/parts/reservations', () => {
    service.getJobReservations(1).subscribe(lines => {
      expect(lines.length).toBe(1);
      expect(lines[0].partId).toBe(2);
    });

    const req = httpMock.expectOne(`${environment.apiBaseUrl}/jobs/1/parts/reservations`);
    expect(req.request.method).toBe('GET');
    req.flush([{ partId: 2, name: 'Synthetic Oil Filter', sku: 'SOF-002', quantity: 1 }]);
  });
});
