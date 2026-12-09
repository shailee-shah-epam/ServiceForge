import { Component } from '@angular/core';
import { finalize } from 'rxjs';
import { ApiError } from '../models/api-error.model';
import { Part } from '../models/part.model';
import { ReservationLineRequest, ReservationLineResponse, ReservationOperationView } from '../models/reservation.model';
import { PartService } from '../services/part.service';
import { ReservationService } from '../services/reservation.service';

@Component({
  selector: 'app-parts-reservation',
  templateUrl: './parts-reservation.component.html',
  styleUrls: ['./parts-reservation.component.css']
})
export class PartsReservationComponent {
  stockPartId: number | null = null;
  stock: Part | null = null;
  stockLoading = false;
  stockError = '';
  stockValidation = '';

  submittedJobId: number | null = null;
  submitJobId: number | null = null;
  lines: ReservationLineRequest[] = [{ partId: 0, quantity: 1 }];
  submitLoading = false;
  submitError = '';
  submitValidation = '';
  submittedOperation: ReservationOperationView | null = null;

  listJobId: number | null = null;
  reservations: ReservationLineResponse[] = [];
  listLoading = false;
  listError = '';
  listValidation = '';

  private stockLookupRequestId = 0;
  private listRequestId = 0;
  private submitRequestId = 0;

  constructor(private partService: PartService, private reservationService: ReservationService) {}

  lookupStock(): void {
    if (!this.isPositiveInteger(this.stockPartId)) {
      this.stockValidation = 'Enter a valid positive part ID.';
      return;
    }

    const partId = Number(this.stockPartId);
    const requestId = ++this.stockLookupRequestId;
    this.stockValidation = '';
    this.stockError = '';
    this.stockLoading = true;

    this.partService.getPart(partId).pipe(finalize(() => {
      if (requestId === this.stockLookupRequestId) {
        this.stockLoading = false;
      }
    })).subscribe({
      next: stock => {
        if (requestId === this.stockLookupRequestId && this.stockPartId === partId) {
          this.stock = stock;
          this.stockError = '';
        }
      },
      error: error => {
        if (requestId === this.stockLookupRequestId && this.stockPartId === partId) {
          this.stockError = this.apiMessage(error);
        }
      }
    });
  }

  addLine(): void {
    this.lines = [...this.lines, { partId: 0, quantity: 1 }];
  }

  removeLine(index: number): void {
    if (this.lines.length > 1) {
      this.lines = this.lines.filter((_, i) => i !== index);
    }
  }

  submitReservations(): void {
    if (!this.isPositiveInteger(this.submitJobId)) {
      this.submitValidation = 'Enter a valid positive job ID.';
      return;
    }
    if (!this.lines.length) {
      this.submitValidation = 'Add at least one reservation line.';
      return;
    }

    const seen = new Set<number>();
    for (const line of this.lines) {
      if (!this.isPositiveInteger(line.partId) || !this.isPositiveInteger(line.quantity)) {
        this.submitValidation = 'Part IDs and quantities must be positive integers.';
        return;
      }
      if (seen.has(Number(line.partId))) {
        this.submitValidation = 'Duplicate partId lines are not allowed.';
        return;
      }
      seen.add(Number(line.partId));
    }

    const jobId = Number(this.submitJobId);
    const requestId = ++this.submitRequestId;
    const request = {
      reservations: this.lines.map(line => ({
        partId: Number(line.partId),
        quantity: Number(line.quantity)
      }))
    };
    this.submitValidation = '';
    this.submitError = '';
    this.submitLoading = true;

    this.reservationService.reserveParts(jobId, request).pipe(finalize(() => {
      if (requestId === this.submitRequestId) {
        this.submitLoading = false;
      }
    })).subscribe({
      next: operation => {
        if (requestId === this.submitRequestId && this.submitJobId === jobId) {
          this.submittedJobId = jobId;
          this.submittedOperation = operation;
          this.submitError = '';
          if (this.listJobId === null || this.listJobId === jobId) {
            this.listJobId = jobId;
            this.loadReservations(jobId);
          }
        }
      },
      error: error => {
        if (requestId === this.submitRequestId && this.submitJobId === jobId) {
          this.submitError = this.apiMessage(error);
        }
      }
    });
  }

  loadReservations(jobId: number | null = this.listJobId): void {
    if (!this.isPositiveInteger(jobId)) {
      this.listValidation = 'Enter a valid positive job ID.';
      return;
    }

    const capturedJobId = Number(jobId);
    const requestId = ++this.listRequestId;
    this.listValidation = '';
    this.listError = '';
    this.listLoading = true;

    this.reservationService.listReservations(capturedJobId).pipe(finalize(() => {
      if (requestId === this.listRequestId && this.listJobId === capturedJobId) {
        this.listLoading = false;
      }
    })).subscribe({
      next: lines => {
        if (requestId === this.listRequestId && this.listJobId === capturedJobId) {
          this.reservations = this.deduplicateLines(lines);
          this.listError = '';
        }
      },
      error: error => {
        if (requestId === this.listRequestId && this.listJobId === capturedJobId) {
          this.listError = this.apiMessage(error);
        }
      }
    });
  }

  private deduplicateLines(lines: ReservationLineResponse[]): ReservationLineResponse[] {
    const byPart = new Map<number, ReservationLineResponse>();
    for (const line of lines) {
      const existing = byPart.get(line.partId);
      if (existing) {
        byPart.set(line.partId, { ...line, quantity: existing.quantity + line.quantity });
      } else {
        byPart.set(line.partId, { ...line });
      }
    }
    return Array.from(byPart.values());
  }

  private isPositiveInteger(value: number | null): boolean {
    return value !== null && Number.isInteger(Number(value)) && Number(value) > 0;
  }

  private apiMessage(error: { error?: ApiError }): string {
    return error.error?.message || 'Could not complete the request.';
  }
}
