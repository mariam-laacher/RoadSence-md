import { Controller, Get, Query } from '@nestjs/common';
import { PriorisationService } from './priorisation.service';

@Controller('priority')
export class PriorisationController {
  constructor(private readonly priorisationService: PriorisationService) {}

  @Get('list')
  async getPriorityList(
    @Query('minSeverity') minSeverity?: string,
    @Query('roadType') roadType?: string,
  ) {
    const filters: any = {};
    if (minSeverity) {
      filters.minSeverity = parseFloat(minSeverity);
    }
    if (roadType) {
      filters.roadType = roadType;
    }

    const list = await this.priorisationService.getPriorityList(filters);
    return {
      count: list.length,
      segments: list,
    };
  }

  @Get('top')
  async getTopPriorities() {
    const segments = await this.priorisationService.getPrioritizedSegments();
    return {
      count: segments.length,
      segments: segments.slice(0, 20),
    };
  }

  @Get('statistics')
  async getStatistics() {
    return await this.priorisationService.getStatistics();
  }

  @Get('health')
  async health() {
    return { status: 'ok' };
  }
}



