import { of, Subject, throwError } from 'rxjs';
import { PartsReservationComponent } from './parts-reservation.component';
import { PartService } from '../services/part.service';
import { ReservationService } from '../services/reservation.service';
import { ReservationOperationView } from '../models/reservation.model';

describe('PartsReservationComponent', () => {
  let partService: jasmine.SpyObj<PartService>;
  let reservationService: jasmine.SpyObj<ReservationService>;
  let component: PartsReservationComponent;

  beforeEach(() => {
    partService = jasmine.createSpyObj<PartService>('PartService', ['getPart']);
    reservationService = jasmine.createSpyObj<ReservationService>('ReservationService',
      ['reserveParts', 'listReservations']);
    component = new PartsReservationComponent(partService, reservationService);
  });

  it('rejects invalid stock lookup and makes no HTTP request', () => {
    component.stockPartId = 0;
    component.lookupStock();

    expect(component.stockValidation).toContain('positive part ID');
    expect(partService.getPart).not.toHaveBeenCalled();
  });

  it('renders a complete stock result without direct HTTP in the component', () => {
    partService.getPart.and.returnValue(of({ id: 1, name: 'Synthetic Filter', sku: 'SYN-FLT-001', quantityAvailable: 10 }));
    component.stockPartId = 1;

    component.lookupStock();

    expect(component.stock?.quantityAvailable).toBe(10);
    expect(partService.getPart).toHaveBeenCalledOnceWith(1);
  });

  it('ignores a stale stock callback and owns loading in the latest lookup', () => {
    const first = new Subject<any>();
    const second = new Subject<any>();
    partService.getPart.and.returnValues(first, second);

    component.stockPartId = 1;
    component.lookupStock();
    component.stockPartId = 2;
    component.lookupStock();

    first.next({ id: 1, name: 'A', sku: 'A', quantityAvailable: 9 });
    first.complete();
    expect(component.stock).toBeNull();

    second.next({ id: 2, name: 'B', sku: 'B', quantityAvailable: 8 });
    second.complete();
    expect(component.stock?.id).toBe(2);
  });

  it('blocks duplicate part lines and makes no submit request', () => {
    component.submitJobId = 1;
    component.lines = [{ partId: 1, quantity: 2 }, { partId: 1, quantity: 3 }];

    component.submitReservations();

    expect(component.submitValidation).toContain('Duplicate');
    expect(reservationService.reserveParts).not.toHaveBeenCalled();
  });

  it('renders replay once and refreshes only the submitted job', () => {
    const replay: ReservationOperationView = {
      replayed: true,
      batch: {
        jobId: 1,
        reservations: [{ partId: 1, name: 'Synthetic Filter', sku: 'SYN-FLT-001', quantity: 2 }]
      }
    };
    reservationService.reserveParts.and.returnValue(of(replay));
    reservationService.listReservations.and.returnValue(of(replay.batch.reservations));
    component.submitJobId = 1;
    component.listJobId = 1;
    component.lines = [{ partId: 1, quantity: 2 }];

    component.submitReservations();

    expect(component.submittedOperation?.replayed).toBeTrue();
    expect(reservationService.reserveParts).toHaveBeenCalledOnceWith(1,
      { reservations: [{ partId: 1, quantity: 2 }] });
    expect(reservationService.listReservations).toHaveBeenCalledOnceWith(1);
  });

  it('preserves prior stock and renders an accessible API error', () => {
    component.stock = { id: 1, name: 'Synthetic Filter', sku: 'SYN-FLT-001', quantityAvailable: 10 };
    partService.getPart.and.returnValue(throwError(() => ({ error: { message: 'No part with id 999' } })));
    component.stockPartId = 999;

    component.lookupStock();

    expect(component.stock?.quantityAvailable).toBe(10);
    expect(component.stockError).toBe('No part with id 999');
  });

  it('deduplicates complete list responses as a final view safety invariant', () => {
    reservationService.listReservations.and.returnValue(of([
      { partId: 1, name: 'Synthetic Filter', sku: 'SYN-FLT-001', quantity: 2 },
      { partId: 1, name: 'Synthetic Filter', sku: 'SYN-FLT-001', quantity: 3 }
    ]));
    component.listJobId = 1;

    component.loadReservations();

    expect(component.reservations.length).toBe(1);
    expect(component.reservations[0].quantity).toBe(5);
  });
});
