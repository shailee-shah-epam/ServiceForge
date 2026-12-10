import { of, throwError } from 'rxjs';

import { PartsReservationComponent } from './parts-reservation.component';
import { PartsReservationService } from '../services/parts-reservation.service';

describe('PartsReservationComponent', () => {
  let service: jasmine.SpyObj<PartsReservationService>;
  let component: PartsReservationComponent;

  beforeEach(() => {
    service = jasmine.createSpyObj<PartsReservationService>('PartsReservationService', [
      'getPart',
      'reserveParts',
      'getJobReservations'
    ]);
    component = new PartsReservationComponent(service);
  });

  it('shows an error when lookup is missing part id', () => {
    component.lookupPartId = null;

    component.lookupPart();

    expect(component.errorMessage).toBe('Enter a part id.');
  });

  it('loads known part stock on lookup', () => {
    service.getPart.and.returnValue(of({ id: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantityAvailable: 12 }));
    component.lookupPartId = 1;

    component.lookupPart();

    expect(service.getPart).toHaveBeenCalledWith(1);
    expect(component.stock.length).toBe(1);
    expect(component.stock[0].sku).toBe('SBP-001');
  });

  it('shows stable backend message for reservation 400/404 errors', () => {
    service.reserveParts.and.returnValue(throwError(() => ({ status: 400, error: { message: 'Duplicate part id 1 in reservation request' } })));
    component.jobId = 1;
    component.lines = [{ partId: 1, quantity: 1 }, { partId: 1, quantity: 2 }];

    component.reserve();

    expect(component.errorMessage).toBe('Duplicate part id 1 in reservation request');
  });

  it('shows generic message for non-400/404 reservation errors', () => {
    service.reserveParts.and.returnValue(throwError(() => ({ status: 500, error: { message: 'internal details' } })));
    component.jobId = 1;
    component.lines = [{ partId: 1, quantity: 1 }];

    component.reserve();

    expect(component.errorMessage).toBe('Unable to process the request');
  });

  it('submits one-or-more lines and refreshes stock plus reservations on success', () => {
    service.reserveParts.and.returnValue(of({ id: 10, jobId: 1, reservations: [] }));
    service.getPart.and.returnValues(
      of({ id: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantityAvailable: 10 }),
      of({ id: 2, name: 'Synthetic Oil Filter', sku: 'SOF-002', quantityAvailable: 7 })
    );
    service.getJobReservations.and.returnValue(of([
      { partId: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantity: 2 },
      { partId: 2, name: 'Synthetic Oil Filter', sku: 'SOF-002', quantity: 1 }
    ]));

    component.jobId = 1;
    component.lines = [
      { partId: 1, quantity: 2 },
      { partId: 2, quantity: 1 }
    ];

    component.reserve();

    expect(service.reserveParts).toHaveBeenCalledWith(1, {
      reservations: [
        { partId: 1, quantity: 2 },
        { partId: 2, quantity: 1 }
      ]
    });
    expect(component.successMessage).toBe('Parts reserved.');
    expect(component.lines.length).toBe(0);
    expect(component.stock.map(part => part.id)).toEqual([1, 2]);
    expect(component.jobReservations.length).toBe(2);
  });

  it('keeps previous successful state unchanged on rejected reservation', () => {
    component.stock = [{ id: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantityAvailable: 10 }];
    component.jobReservations = [{ partId: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantity: 2 }];
    service.reserveParts.and.returnValue(throwError(() => ({ status: 404, error: { message: 'No job with id 999' } })));

    component.jobId = 999;
    component.lines = [{ partId: 1, quantity: 1 }];

    component.reserve();

    expect(component.errorMessage).toBe('No job with id 999');
    expect(component.stock).toEqual([
      { id: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantityAvailable: 10 }
    ]);
    expect(component.jobReservations).toEqual([
      { partId: 1, name: 'Synthetic Brake Pad', sku: 'SBP-001', quantity: 2 }
    ]);
  });

  it('loads job reservations for an existing job', () => {
    service.getJobReservations.and.returnValue(of([
      { partId: 3, name: 'Synthetic Spark Plug', sku: 'SSP-003', quantity: 4 }
    ]));
    component.jobId = 1;

    component.viewJobReservations();

    expect(service.getJobReservations).toHaveBeenCalledWith(1);
    expect(component.jobReservations.length).toBe(1);
    expect(component.jobReservations[0].partId).toBe(3);
  });

  it('shows an error when viewing job reservations without job id', () => {
    component.jobId = null;

    component.viewJobReservations();

    expect(component.errorMessage).toBe('Enter a job id.');
  });
});
