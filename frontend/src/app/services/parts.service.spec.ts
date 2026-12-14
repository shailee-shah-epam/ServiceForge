import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { PartsService } from './parts.service';
import { environment } from '../../environments/environment';

const base = environment.apiBaseUrl;

describe('PartsService', () => {
  let service: PartsService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    service = TestBed.inject(PartsService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  it('getParts sends no search parameter when the text is blank', () => {
    service.getParts('   ').subscribe();

    const req = httpMock.expectOne(`${base}/parts`);
    expect(req.request.method).toBe('GET');
    expect(req.request.params.has('search')).toBeFalse();
    req.flush([]);
  });

  it('getParts sends the trimmed search text', () => {
    service.getParts(' oil ').subscribe();

    httpMock.expectOne(`${base}/parts?search=oil`).flush([]);
  });

  it('getPartStock calls the stock route for the part', () => {
    service.getPartStock(1).subscribe();

    const req = httpMock.expectOne(`${base}/parts/1/stock`);
    expect(req.request.method).toBe('GET');
    req.flush({ partId: 1, quantityAvailable: 10, quantityReserved: 0 });
  });

  it('reserveParts posts to the job route with the request body', () => {
    const body = { parts: [{ partId: 1, quantity: 2 }] };
    service.reserveParts(1, body).subscribe();

    const req = httpMock.expectOne(`${base}/jobs/1/parts-reservations`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(body);
    req.flush({ jobId: 1, reservations: [] }, { status: 201, statusText: 'Created' });
  });
});
