import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { HttpClientModule } from '@angular/common/http';
import { FormsModule } from '@angular/forms';

import { AppComponent } from './app.component';
import { TechnicianCalendarComponent } from './technician-calendar/technician-calendar.component';
import { PartsInventoryComponent } from './parts-inventory/parts-inventory.component';
import { PartsReservationFormComponent } from './parts-inventory/parts-reservation-form.component';

@NgModule({
  declarations: [
    AppComponent,
    TechnicianCalendarComponent,
    PartsInventoryComponent,
    PartsReservationFormComponent
  ],
  imports: [
    BrowserModule,
    HttpClientModule,
    FormsModule
  ],
  providers: [],
  bootstrap: [AppComponent]
})
export class AppModule { }
