import { Module } from '@nestjs/common';
import { PriorisationController } from './priorisation.controller';
import { PriorisationService } from './priorisation.service';

@Module({
  imports: [],
  controllers: [PriorisationController],
  providers: [PriorisationService],
})
export class AppModule {}



