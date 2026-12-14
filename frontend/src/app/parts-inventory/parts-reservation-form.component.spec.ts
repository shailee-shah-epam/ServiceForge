import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FormsModule } from '@angular/forms';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { By } from '@angular/platform-browser';
import { PartsReservationFormComponent } from './parts-reservation-form.component';
import { environment } from '../../environments/environment';
import { PartStock, PartsReservationResponse } from '../models/part.model';
import { Job } from '../models/job.model';

const base = environment.apiBaseUrl;
const reserveUrl = `${base}/jobs/1/parts-reservations`;
const brakeStock: PartStock = { partId: 1, quantityAvailable: 10, quantityReserved: 0 };
const technicians = [{ id: 1, name: 'Jordan Reyes', region: 'North' }];
const scheduledJob: Job = {
  id: 1, technicianId: 1, customerName: 'Test Customer',
  startTime: '2030-01-01T09:00:00', endTime: '2030-01-01T10:00:00', status: 'SCHEDULED'
};
const reservationResponse: PartsReservationResponse = {
  jobId: 1,
  reservations: [{ partId: 1, quantityAdded: 2, quantityReservedForJob: 2 }]
};

describe('PartsReservationFormComponent', () => {
  let fixture: ComponentFixture<PartsReservationFormComponent>;
  let component: PartsReservationFormComponent;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [FormsModule],
      declarations: [PartsReservationFormComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    fixture = TestBed.createComponent(PartsReservationFormComponent);
    component = fixture.componentInstance;
    httpMock = TestBed.inject(HttpTestingController);
  });

  function load(jobs: Job[] = [scheduledJob]): void {
    fixture.componentRef.setInput('part', brakeStock);
    fixture.componentRef.setInput('partName', 'Brake Pad Set');
    fixture.detectChanges();
    httpMock.expectOne(`${base}/technicians`).flush(technicians);
    httpMock.expectOne(`${base}/technicians/1/jobs`).flush(jobs);
    fixture.detectChanges();
  }

  function submitButton(): HTMLButtonElement {
    return fixture.debugElement.query(By.css('button')).nativeElement as HTMLButtonElement;
  }

  function text(): string {
    return fixture.nativeElement.textContent as string;
  }

  it('shows job ID, customer, start and end', () => {
    load();

    expect(text()).toContain('Job ID: 1');
    expect(text()).toContain('Test Customer');
    expect(text()).toContain('2030-01-01T09:00:00');
    expect(text()).toContain('2030-01-01T10:00:00');
  });

  it('lists only SCHEDULED jobs in the job dropdown', () => {
    load([
      scheduledJob,
      { ...scheduledJob, id: 2, status: 'COMPLETED' },
      { ...scheduledJob, id: 3, status: 'CANCELLED' }
    ]);

    expect(component.scheduledJobs.map(job => job.id)).toEqual([1]);
    expect(fixture.debugElement.queryAll(By.css('select[name="job"] option')).length).toBe(1);
  });

  it('shows No scheduled jobs and disables submit when none is scheduled', () => {
    load([{ ...scheduledJob, status: 'COMPLETED' }]);
    component.quantity = 1;
    fixture.detectChanges();

    expect(text()).toContain('No scheduled jobs');
    expect(submitButton().disabled).toBeTrue();
  });

  it('blocks quantity 0, negative, 11 and above stock without a request', () => {
    load();

    for (const quantity of [0, -1, 11]) {
      component.quantity = quantity;
      fixture.detectChanges();
      component.submit();

      expect(component.canSubmit).toBeFalse();
      expect(submitButton().disabled).toBeTrue();
    }
    expect(text()).toContain('quantity must be between 1 and 10');

    component.part = { ...brakeStock, quantityAvailable: 3 };
    component.quantity = 4;
    fixture.detectChanges();
    component.submit();

    expect(text()).toContain('quantity must be between 1 and 3');
    httpMock.expectNone(reserveUrl);
  });

  it('shows no-stock message when quantityAvailable is 0', () => {
    load();
    component.part = { ...brakeStock, quantityAvailable: 0 };
    component.quantity = 1;
    fixture.detectChanges();

    expect(text()).toContain('No stock available for this part');
    expect(submitButton().disabled).toBeTrue();
  });

  it('disables submit and shows loading while in flight', () => {
    load();
    component.quantity = 2;
    fixture.detectChanges();
    component.submit();

    const req = httpMock.expectOne(reserveUrl);
    fixture.detectChanges();

    expect(submitButton().disabled).toBeTrue();
    expect(text()).toContain('Reserving...');

    req.flush(reservationResponse, { status: 201, statusText: 'Created' });
  });

  it('shows confirmation and emits reserved on 201', () => {
    load();
    const reservedSpy = jasmine.createSpy('reserved');
    component.reserved.subscribe(reservedSpy);
    component.quantity = 2;
    fixture.detectChanges();
    component.submit();

    const req = httpMock.expectOne(reserveUrl);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ parts: [{ partId: 1, quantity: 2 }] });
    req.flush(reservationResponse, { status: 201, statusText: 'Created' });
    fixture.detectChanges();

    expect(reservedSpy).toHaveBeenCalledWith(reservationResponse);
    expect(text()).toContain('Reserved 2 of Brake Pad Set for job 1.');
  });

  it('shows the ApiError message for 400, 404 and 409', () => {
    load();
    component.quantity = 2;

    const failures: Array<[number, string]> = [
      [400, 'parts[0].quantity must be at least 1'],
      [404, 'No job with id 1'],
      [409, 'Insufficient stock for part 1: requested 2, available 1']
    ];
    for (const [status, message] of failures) {
      component.submit();
      httpMock.expectOne(reserveUrl).flush({ message }, { status, statusText: 'Error' });
      fixture.detectChanges();

      expect(text()).toContain(message);
      expect(component.inFlight).toBeFalse();
    }
  });
});
