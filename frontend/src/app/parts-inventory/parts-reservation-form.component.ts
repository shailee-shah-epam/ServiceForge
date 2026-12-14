import { Component, EventEmitter, Input, OnDestroy, OnInit, Output } from '@angular/core';
import { EMPTY, Subject, Subscription, catchError, switchMap, tap } from 'rxjs';
import { Job } from '../models/job.model';
import { PartStock, PartsReservationResponse } from '../models/part.model';
import { Technician } from '../models/technician.model';
import { PartsService } from '../services/parts.service';
import { TechnicianService } from '../services/technician.service';

const MAX_UNITS_PER_LINE = 10;

@Component({
  selector: 'app-parts-reservation-form',
  templateUrl: './parts-reservation-form.component.html',
  styleUrls: ['./parts-reservation-form.component.css']
})
export class PartsReservationFormComponent implements OnInit, OnDestroy {

  @Input({ required: true }) part!: PartStock;
  @Input({ required: true }) partName!: string;
  @Output() reserved = new EventEmitter<PartsReservationResponse>();

  technicians: Technician[] = [];
  selectedTechnicianId: number | null = null;
  scheduledJobs: Job[] = [];
  selectedJobId: number | null = null;
  quantity: number | null = null;

  inFlight = false;
  loadError = '';
  confirmation = '';
  errorMessage = '';

  private readonly technicianChanges = new Subject<number>();
  private readonly subscriptions: Subscription[] = [];

  constructor(
    private technicianService: TechnicianService,
    private partsService: PartsService
  ) {}

  ngOnInit(): void {
    this.subscriptions.push(
      this.technicianChanges.pipe(
        switchMap(technicianId => this.technicianService.getJobsForTechnician(technicianId).pipe(
          tap(jobs => this.setScheduledJobs(jobs)),
          catchError(() => {
            this.scheduledJobs = [];
            this.selectedJobId = null;
            this.loadError = 'Could not load jobs. Try again.';
            return EMPTY;
          })
        ))
      ).subscribe(),
      this.technicianService.getTechnicians().subscribe({
        next: technicians => {
          this.technicians = technicians;
          if (technicians.length > 0) {
            this.onTechnicianChange(technicians[0].id);
          }
        },
        error: () => {
          this.loadError = 'Could not load technicians. Try again.';
        }
      })
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.forEach(subscription => subscription.unsubscribe());
  }

  onTechnicianChange(technicianId: number): void {
    this.selectedTechnicianId = technicianId;
    this.technicianChanges.next(technicianId);
  }

  get selectedJob(): Job | null {
    return this.scheduledJobs.find(job => job.id === this.selectedJobId) ?? null;
  }

  get maxQuantity(): number {
    return Math.min(MAX_UNITS_PER_LINE, this.part.quantityAvailable);
  }

  get hasValidQuantity(): boolean {
    const quantity = this.quantity;
    return quantity !== null && Number.isInteger(quantity) && quantity >= 1 && quantity <= this.maxQuantity;
  }

  get quantityMessage(): string {
    if (this.part.quantityAvailable === 0) {
      return 'No stock available for this part';
    }
    if (this.quantity === null || this.hasValidQuantity) {
      return '';
    }
    return `quantity must be between 1 and ${this.maxQuantity}`;
  }

  get canSubmit(): boolean {
    return !this.inFlight && this.selectedJob !== null && this.hasValidQuantity;
  }

  submit(): void {
    const job = this.selectedJob;
    const quantity = this.quantity;
    if (!this.canSubmit || job === null || quantity === null) {
      return;
    }

    this.inFlight = true;
    this.confirmation = '';
    this.errorMessage = '';
    this.partsService.reserveParts(job.id, {
      parts: [{ partId: this.part.partId, quantity }]
    }).subscribe({
      next: response => {
        this.inFlight = false;
        this.confirmation = `Reserved ${quantity} of ${this.partName} for job ${job.id}.`;
        this.reserved.emit(response);
      },
      error: (err) => {
        this.inFlight = false;
        this.errorMessage = err?.error?.message || 'Could not reserve parts. Try again.';
      }
    });
  }

  private setScheduledJobs(jobs: Job[]): void {
    this.scheduledJobs = jobs.filter(job => job.status === 'SCHEDULED');
    this.selectedJobId = this.scheduledJobs.length > 0 ? this.scheduledJobs[0].id : null;
    this.loadError = '';
  }
}
