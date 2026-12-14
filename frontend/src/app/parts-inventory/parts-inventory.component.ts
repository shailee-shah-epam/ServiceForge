import { Component, OnDestroy, OnInit } from '@angular/core';
import { BehaviorSubject, EMPTY, Subject, Subscription, catchError, distinctUntilChanged, map, merge, switchMap, tap } from 'rxjs';
import { Part, PartStock } from '../models/part.model';
import { PartsService } from '../services/parts.service';

@Component({
  selector: 'app-parts-inventory',
  templateUrl: './parts-inventory.component.html',
  styleUrls: ['./parts-inventory.component.css']
})
export class PartsInventoryComponent implements OnInit, OnDestroy {

  searchText = '';
  parts: Part[] = [];
  loadingParts = false;
  listError = '';

  selectedPartId: number | null = null;
  selectedPartName = '';
  stock: PartStock | null = null;
  loadingStock = false;
  stockError = '';

  private readonly searchTerms = new BehaviorSubject<string>('');
  private readonly listRefreshes = new Subject<void>();
  private readonly stockRequests = new Subject<number>();
  private readonly subscriptions: Subscription[] = [];

  constructor(private partsService: PartsService) {}

  ngOnInit(): void {
    this.subscriptions.push(
      merge(
        this.searchTerms.pipe(distinctUntilChanged()),
        this.listRefreshes.pipe(map(() => this.searchTerms.value))
      ).pipe(
        switchMap(term => {
          this.loadingParts = true;
          this.listError = '';
          return this.partsService.getParts(term).pipe(
            tap(parts => {
              this.parts = parts;
              this.loadingParts = false;
            }),
            catchError(() => {
              this.parts = [];
              this.loadingParts = false;
              this.listError = 'Could not load parts. Try again.';
              return EMPTY;
            })
          );
        })
      ).subscribe(),

      this.stockRequests.pipe(
        switchMap(partId => {
          this.loadingStock = true;
          this.stockError = '';
          return this.partsService.getPartStock(partId).pipe(
            tap(stock => {
              this.stock = stock;
              this.loadingStock = false;
            }),
            catchError(() => {
              this.stock = null;
              this.loadingStock = false;
              this.stockError = 'Could not load stock. Try again.';
              return EMPTY;
            })
          );
        })
      ).subscribe()
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.forEach(subscription => subscription.unsubscribe());
  }

  onSearchChange(value: string): void {
    this.searchText = value;
    this.searchTerms.next(value.trim());
  }

  selectPart(part: Part): void {
    this.selectedPartId = part.id;
    this.selectedPartName = part.name;
    this.stock = null;
    this.stockRequests.next(part.id);
  }

  onReserved(): void {
    this.listRefreshes.next();
    if (this.selectedPartId !== null) {
      this.stockRequests.next(this.selectedPartId);
    }
  }
}
