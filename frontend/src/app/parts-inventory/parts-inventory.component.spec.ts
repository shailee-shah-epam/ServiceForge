import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FormsModule } from '@angular/forms';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { By } from '@angular/platform-browser';
import { PartsInventoryComponent } from './parts-inventory.component';
import { PartsReservationFormComponent } from './parts-reservation-form.component';
import { environment } from '../../environments/environment';
import { Part, PartStock, PartsReservationResponse } from '../models/part.model';

const base = environment.apiBaseUrl;
const brake: Part = { id: 1, name: 'Brake Pad Set', sku: 'SF-BRK-001', quantityAvailable: 10, quantityReserved: 0 };
const oil: Part = { id: 2, name: 'Oil Filter', sku: 'SF-OIL-002', quantityAvailable: 5, quantityReserved: 0 };

describe('PartsInventoryComponent', () => {
  let fixture: ComponentFixture<PartsInventoryComponent>;
  let component: PartsInventoryComponent;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [FormsModule],
      declarations: [PartsInventoryComponent, PartsReservationFormComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    fixture = TestBed.createComponent(PartsInventoryComponent);
    component = fixture.componentInstance;
    httpMock = TestBed.inject(HttpTestingController);
  });

  function text(): string {
    return fixture.nativeElement.textContent as string;
  }

  function partButton(name: string): HTMLButtonElement {
    const buttons = fixture.debugElement.queryAll(By.css('.part-list button'));
    return buttons.find(b => (b.nativeElement as HTMLElement).textContent?.trim() === name)!.nativeElement;
  }

  // The reservation form loads technicians once stock is shown; answer that request with no technicians.
  function answerFormRequests(): void {
    httpMock.match(`${base}/technicians`).forEach(req => req.flush([]));
  }

  it('lists name, SKU and availability and shows loading', () => {
    fixture.detectChanges();

    expect(text()).toContain('Loading parts...');

    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);
    fixture.detectChanges();

    expect(text()).not.toContain('Loading parts...');
    expect(text()).toContain('Brake Pad Set');
    expect(text()).toContain('SF-BRK-001');
    expect(text()).toContain('available 10');
  });

  it('filters by name or SKU', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);

    component.onSearchChange(' oil ');
    httpMock.expectOne(`${base}/parts?search=oil`).flush([oil]);
    fixture.detectChanges();

    expect(text()).toContain('Oil Filter');
    expect(text()).not.toContain('Brake Pad Set');
  });

  it('ignores a late response for an older search term', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);

    component.onSearchChange('oil');
    const older = httpMock.expectOne(`${base}/parts?search=oil`);
    component.onSearchChange('brake');
    httpMock.expectOne(`${base}/parts?search=brake`).flush([brake]);
    fixture.detectChanges();

    expect(older.cancelled).toBeTrue();
    expect(component.parts).toEqual([brake]);
    expect(text()).not.toContain('Oil Filter');
  });

  it('fetches and shows the stock of the selected part', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);
    fixture.detectChanges();

    partButton('Brake Pad Set').click();
    httpMock.expectOne(`${base}/parts/1/stock`)
      .flush({ partId: 1, quantityAvailable: 10, quantityReserved: 0 } as PartStock);
    fixture.detectChanges();
    answerFormRequests();

    expect(text()).toContain('Available: 10');
    expect(text()).toContain('Reserved: 0');
  });

  it('refreshes stock after reserved', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);
    fixture.detectChanges();
    partButton('Brake Pad Set').click();
    httpMock.expectOne(`${base}/parts/1/stock`)
      .flush({ partId: 1, quantityAvailable: 10, quantityReserved: 0 } as PartStock);
    fixture.detectChanges();
    answerFormRequests();

    const form = fixture.debugElement.query(By.directive(PartsReservationFormComponent))
      .componentInstance as PartsReservationFormComponent;
    const response: PartsReservationResponse = {
      jobId: 1,
      reservations: [{ partId: 1, quantityAdded: 2, quantityReservedForJob: 2 }]
    };
    form.reserved.emit(response);

    httpMock.expectOne(`${base}/parts`).flush([{ ...brake, quantityAvailable: 8, quantityReserved: 2 }]);
    httpMock.expectOne(`${base}/parts/1/stock`)
      .flush({ partId: 1, quantityAvailable: 8, quantityReserved: 2 } as PartStock);
    fixture.detectChanges();

    expect(text()).toContain('Available: 8');
    expect(text()).toContain('Reserved: 2');
  });

  it('shows error state and clears stock on failure', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);
    fixture.detectChanges();

    partButton('Brake Pad Set').click();
    httpMock.expectOne(`${base}/parts/1/stock`)
      .flush({ partId: 1, quantityAvailable: 10, quantityReserved: 0 } as PartStock);
    fixture.detectChanges();
    answerFormRequests();

    partButton('Oil Filter').click();
    httpMock.expectOne(`${base}/parts/2/stock`).flush(
      { message: 'No part with id 2' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    answerFormRequests();

    expect(component.stock).toBeNull();
    expect(text()).toContain('Could not load stock. Try again.');
    expect(text()).not.toContain('Available: 10');

    component.onSearchChange('zzz');
    httpMock.expectOne(`${base}/parts?search=zzz`).flush(null, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();

    expect(component.parts).toEqual([]);
    expect(text()).toContain('Could not load parts. Try again.');
  });

  it('clears the previous part\'s stock when another part is selected', () => {
    fixture.detectChanges();
    httpMock.expectOne(`${base}/parts`).flush([brake, oil]);
    fixture.detectChanges();

    partButton('Brake Pad Set').click();
    const firstStock = httpMock.expectOne(`${base}/parts/1/stock`);
    firstStock.flush({ partId: 1, quantityAvailable: 10, quantityReserved: 0 } as PartStock);
    fixture.detectChanges();
    answerFormRequests();

    partButton('Oil Filter').click();
    expect(component.stock).toBeNull();
    fixture.detectChanges();
    expect(text()).not.toContain('Available: 10');

    const secondStock = httpMock.expectOne(`${base}/parts/2/stock`);
    secondStock.flush({ partId: 2, quantityAvailable: 5, quantityReserved: 0 } as PartStock);
    fixture.detectChanges();
    answerFormRequests();

    expect(component.stock?.partId).toBe(2);
    expect(text()).toContain('Available: 5');
  });
});
