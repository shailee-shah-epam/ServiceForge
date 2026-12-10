import { Component } from '@angular/core';
import { Part } from '../models/part.model';
import { ReservationLine, ReservationLineRequest } from '../models/reservation.model';
import { PartsReservationService } from '../services/parts-reservation.service';

const GENERIC_ERROR = 'Unable to process the request';

@Component({
  selector: 'app-parts-reservation',
  templateUrl: './parts-reservation.component.html',
  styleUrls: ['./parts-reservation.component.css']
})
export class PartsReservationComponent {

  jobId: number | null = null;
  lookupPartId: number | null = null;
  linePartId: number | null = null;
  lineQuantity: number | null = null;

  stock: Part[] = [];
  lines: ReservationLineRequest[] = [];
  jobReservations: ReservationLine[] = [];

  successMessage = '';
  errorMessage = '';

  constructor(private partsService: PartsReservationService) {}

  lookupPart(): void {
    this.clearMessages();
    if (this.lookupPartId === null) {
      this.errorMessage = 'Enter a part id.';
      return;
    }
    this.fetchPart(this.lookupPartId);
  }

  addLine(): void {
    this.lines = [...this.lines, { partId: this.linePartId, quantity: this.lineQuantity }];
    this.linePartId = null;
    this.lineQuantity = null;
  }

  removeLine(index: number): void {
    this.lines = this.lines.filter((_, i) => i !== index);
  }

  reserve(): void {
    this.clearMessages();
    if (this.jobId === null) {
      this.errorMessage = 'Enter a job id.';
      return;
    }
    const jobId = this.jobId;
    const submitted = this.lines;
    this.partsService.reserveParts(jobId, { reservations: submitted }).subscribe({
      next: () => {
        this.successMessage = 'Parts reserved.';
        this.lines = [];
        submitted.forEach(line => {
          if (line.partId !== null) {
            this.fetchPart(line.partId);
          }
        });
        this.loadJobReservations(jobId);
      },
      error: err => this.errorMessage = this.toMessage(err)
    });
  }

  viewJobReservations(): void {
    this.clearMessages();
    if (this.jobId === null) {
      this.errorMessage = 'Enter a job id.';
      return;
    }
    this.loadJobReservations(this.jobId);
  }

  private fetchPart(partId: number): void {
    this.partsService.getPart(partId).subscribe({
      next: part => {
        const others = this.stock.filter(p => p.id !== part.id);
        this.stock = [...others, part].sort((a, b) => a.id - b.id);
      },
      error: err => this.errorMessage = this.toMessage(err)
    });
  }

  private loadJobReservations(jobId: number): void {
    this.partsService.getJobReservations(jobId).subscribe({
      next: reservations => this.jobReservations = reservations,
      error: err => this.errorMessage = this.toMessage(err)
    });
  }

  private clearMessages(): void {
    this.successMessage = '';
    this.errorMessage = '';
  }

  // Only the backend's stable 400/404 message is shown; anything else gets a generic text.
  private toMessage(err: any): string {
    const message = err?.error?.message;
    if ((err?.status === 400 || err?.status === 404) && typeof message === 'string') {
      return message;
    }
    return GENERIC_ERROR;
  }
}
